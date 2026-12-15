package dev.koe.voice

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.ColorStateList
import android.inputmethodservice.InputMethodService
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.WindowInsets
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.ImageButton
import android.widget.TextView
import java.util.concurrent.Executors
import kotlin.concurrent.thread

/** 音声入力キーボード。マイクをタップして話し、もう一度タップすると認識して入力する。 */
class KoeIme : InputMethodService() {
    private enum class State { IDLE, RECORDING, BUSY }

    private val main = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private var state = State.IDLE
    private var status: TextView? = null
    private var mic: ImageButton? = null

    @Volatile private var recording = false
    @Volatile private var discard = false

    override fun onCreateInputView(): View {
        val root = layoutInflater.inflate(R.layout.ime, null)
        status = root.findViewById(R.id.status)
        mic = root.findViewById<ImageButton>(R.id.mic).also { it.setOnClickListener { onMicTap() } }

        root.findViewById<View>(R.id.keyComma).setOnClickListener { commit("、") }
        root.findViewById<View>(R.id.keyPeriod).setOnClickListener { commit("。") }
        root.findViewById<View>(R.id.keySpace).setOnClickListener { commit(" ") }
        root.findViewById<View>(R.id.keyEnter).setOnClickListener { onEnter() }
        root.findViewById<View>(R.id.keySwitch).setOnClickListener { switchKeyboard() }
        setupRepeatingDelete(root.findViewById(R.id.keyDelete))

        // Android 15 以降はナビゲーションバーの下まで描画されるので、その分だけ下に余白を足す
        val basePadding = root.paddingBottom
        root.setOnApplyWindowInsetsListener { v, insets ->
            val bottom = if (Build.VERSION.SDK_INT >= 30) {
                insets.getInsets(WindowInsets.Type.systemBars()).bottom
            } else {
                @Suppress("DEPRECATION") insets.systemWindowInsetBottom
            }
            v.setPadding(v.paddingLeft, v.paddingTop, v.paddingRight, basePadding + bottom)
            insets
        }
        return root
    }

    override fun onStartInputView(info: EditorInfo?, restarting: Boolean) {
        super.onStartInputView(info, restarting)
        if (state == State.IDLE) showIdle()
        if (isSetUp() && !Engine.isLoaded) {
            status?.setText(R.string.ime_loading)
            worker.execute {
                val failure = runCatching { Engine.load(applicationContext) }.exceptionOrNull()
                main.post {
                    if (failure != null) status?.text = "モデルを読み込めません: ${failure.message}"
                    else if (state == State.IDLE) showIdle()
                }
            }
        }
    }

    override fun onFinishInputView(finishingInput: Boolean) {
        super.onFinishInputView(finishingInput)
        if (state == State.RECORDING) { // キーボードが閉じたら録音は捨てる
            discard = true
            recording = false
        }
    }

    override fun onDestroy() {
        recording = false
        worker.shutdown()
        super.onDestroy()
    }

    private fun isSetUp() =
        checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED &&
            ModelStore.isReady(this)

    private fun onMicTap() {
        when (state) {
            State.IDLE -> if (isSetUp()) startRecording() else {
                startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            }
            State.RECORDING -> recording = false // 録音スレッドが止まり、認識へ進む
            State.BUSY -> Unit
        }
    }

    private fun startRecording() {
        val sr = AudioSplit.SAMPLE_RATE
        val minBuf = AudioRecord.getMinBufferSize(sr, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val rec = try {
            AudioRecord(
                MediaRecorder.AudioSource.VOICE_RECOGNITION, sr,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(minBuf, sr * 2),
            )
        } catch (e: SecurityException) {
            null
        }
        if (rec == null || rec.state != AudioRecord.STATE_INITIALIZED) {
            rec?.release()
            status?.text = "マイクを開けません"
            return
        }
        rec.startRecording()
        recording = true
        discard = false
        setState(State.RECORDING)
        thread(name = "koe-record") {
            var pcm = ShortArray(sr * 30)
            var n = 0
            val buf = ShortArray(1600)
            while (recording && n < sr * MAX_SECONDS) {
                val read = rec.read(buf, 0, buf.size)
                if (read < 0) break
                if (n + read > pcm.size) pcm = pcm.copyOf(pcm.size * 2)
                System.arraycopy(buf, 0, pcm, n, read)
                n += read
            }
            recording = false
            rec.stop()
            rec.release()
            if (discard || n < sr * 3 / 10) {
                main.post { setState(State.IDLE) }
                return@thread
            }
            main.post { setState(State.BUSY) }
            val samples = FloatArray(n) { pcm[it] / 32768f }
            worker.execute { recognize(samples) }
        }
    }

    private fun recognize(samples: FloatArray) {
        val result = runCatching { TextCleaner.clean(Engine.transcribe(applicationContext, samples)) }
        main.post {
            setState(State.IDLE)
            val text = result.getOrNull()
            when {
                result.isFailure -> status?.text = "エラー: ${result.exceptionOrNull()?.message}"
                text.isNullOrEmpty() -> status?.setText(R.string.ime_empty)
                else -> commit(text)
            }
        }
    }

    private fun setState(s: State) {
        state = s
        when (s) {
            State.IDLE -> showIdle()
            State.RECORDING -> {
                status?.setText(R.string.ime_recording)
                mic?.backgroundTintList = ColorStateList.valueOf(0xFFC62828.toInt())
            }
            State.BUSY -> {
                status?.setText(R.string.ime_busy)
                mic?.backgroundTintList = ColorStateList.valueOf(0xFF546E7A.toInt())
            }
        }
    }

    private fun showIdle() {
        status?.setText(if (isSetUp()) R.string.ime_ready else R.string.ime_need_setup)
        mic?.backgroundTintList = ColorStateList.valueOf(0xFF1565C0.toInt())
    }

    private fun commit(text: String) {
        currentInputConnection?.commitText(text, 1)
    }

    private fun onEnter() {
        val info = currentInputEditorInfo
        val action = (info?.imeOptions ?: 0) and EditorInfo.IME_MASK_ACTION
        val noAction = ((info?.imeOptions ?: 0) and EditorInfo.IME_FLAG_NO_ENTER_ACTION) != 0
        if (!noAction && action != EditorInfo.IME_ACTION_NONE && action != EditorInfo.IME_ACTION_UNSPECIFIED) {
            currentInputConnection?.performEditorAction(action) // 検索・送信などのボタンとして働く
        } else {
            commit("\n")
        }
    }

    private fun switchKeyboard() {
        val switched = Build.VERSION.SDK_INT >= 28 && switchToPreviousInputMethod()
        if (!switched) getSystemService(InputMethodManager::class.java).showInputMethodPicker()
    }

    /** 押しっぱなしで連続削除。 */
    private fun setupRepeatingDelete(key: View) {
        val repeat = object : Runnable {
            override fun run() {
                sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL)
                main.postDelayed(this, 60)
            }
        }
        key.setOnTouchListener { v, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    v.isPressed = true
                    sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL)
                    main.postDelayed(repeat, 400)
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    v.isPressed = false
                    main.removeCallbacks(repeat)
                    if (event.actionMasked == MotionEvent.ACTION_UP) v.performClick()
                }
            }
            true
        }
    }

    private companion object {
        const val MAX_SECONDS = 300
    }
}
