package dev.koe.voice

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.ProgressBar
import android.widget.TextView

/** 初期設定の画面: マイク許可 → モデル取得 → キーボード有効化。 */
class MainActivity : Activity() {
    private val handler = Handler(Looper.getMainLooper())
    private lateinit var btnMic: Button
    private lateinit var btnModel: Button
    private lateinit var btnEnable: Button
    private lateinit var progress: ProgressBar
    private lateinit var modelStatus: TextView

    private val poll = object : Runnable {
        override fun run() {
            refresh()
            if (ModelStore.downloading) handler.postDelayed(this, 300)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        btnMic = findViewById(R.id.btnMic)
        btnModel = findViewById(R.id.btnModel)
        btnEnable = findViewById(R.id.btnEnable)
        progress = findViewById(R.id.progress)
        modelStatus = findViewById(R.id.modelStatus)

        btnMic.setOnClickListener { requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1) }
        btnModel.setOnClickListener {
            ModelStore.startDownload(this)
            handler.post(poll)
        }
        btnEnable.setOnClickListener { startActivity(Intent(Settings.ACTION_INPUT_METHOD_SETTINGS)) }
        findViewById<Button>(R.id.btnPick).setOnClickListener {
            getSystemService(InputMethodManager::class.java).showInputMethodPicker()
        }
    }

    override fun onResume() {
        super.onResume()
        handler.post(poll)
    }

    override fun onPause() {
        super.onPause()
        handler.removeCallbacks(poll)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (grantResults.firstOrNull() == PackageManager.PERMISSION_DENIED &&
            !shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO)
        ) {
            // 「今後表示しない」で拒否済みのときはアプリ設定から許可してもらう
            startActivity(
                Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.fromParts("package", packageName, null))
            )
        }
        refresh()
    }

    private fun refresh() {
        val micOk = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        mark(btnMic, R.string.step_mic, micOk)

        val modelOk = ModelStore.isReady(this)
        val downloading = ModelStore.downloading
        mark(btnModel, R.string.step_model, modelOk)
        if (downloading) btnModel.isEnabled = false
        progress.visibility = if (downloading) View.VISIBLE else View.GONE
        progress.progress = ModelStore.percent
        val err = ModelStore.error
        modelStatus.visibility = if (err != null && !modelOk && !downloading) View.VISIBLE else View.GONE
        modelStatus.text = "ダウンロードに失敗しました: $err\nもう一度押すとやり直します。"
        if (downloading) {
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        } else {
            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }

        val imeOn = getSystemService(InputMethodManager::class.java)
            .enabledInputMethodList.any { it.packageName == packageName }
        mark(btnEnable, R.string.step_enable, imeOn)
    }

    private fun mark(button: Button, label: Int, done: Boolean) {
        button.text = if (done) getString(label) + "  ✓ " + getString(R.string.done) else getString(label)
        button.isEnabled = !done
    }
}
