package dev.koe.voice

import android.content.Context
import com.k2fsa.sherpa.onnx.FeatureConfig
import com.k2fsa.sherpa.onnx.OfflineModelConfig
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig
import com.k2fsa.sherpa.onnx.OfflineSenseVoiceModelConfig
import java.io.File

/** sherpa-onnx (SenseVoice) による端末内の音声認識。モデルの読み込みは1回だけ。 */
object Engine {
    private var recognizer: OfflineRecognizer? = null

    val isLoaded: Boolean
        @Synchronized get() = recognizer != null

    @Synchronized
    fun load(ctx: Context): OfflineRecognizer {
        recognizer?.let { return it }
        val dir = ModelStore.dir(ctx)
        val config = OfflineRecognizerConfig(
            featConfig = FeatureConfig(sampleRate = AudioSplit.SAMPLE_RATE, featureDim = 80),
            modelConfig = OfflineModelConfig(
                senseVoice = OfflineSenseVoiceModelConfig(
                    model = File(dir, ModelStore.MODEL_FILE).absolutePath,
                    language = "ja",
                    useInverseTextNormalization = true, // 句読点と数字の整形
                ),
                tokens = File(dir, ModelStore.TOKENS_FILE).absolutePath,
                numThreads = Runtime.getRuntime().availableProcessors().coerceIn(2, 4),
            ),
        )
        // assetManager = null でファイルパスから読み込む
        return OfflineRecognizer(assetManager = null, config = config).also { recognizer = it }
    }

    @Synchronized
    fun transcribe(ctx: Context, samples: FloatArray): String {
        val rec = load(ctx)
        val sb = StringBuilder()
        for (chunk in AudioSplit.split(samples)) {
            val stream = rec.createStream()
            try {
                stream.acceptWaveform(chunk, AudioSplit.SAMPLE_RATE)
                rec.decode(stream)
                val text = rec.getResult(stream).text.trim()
                if (text.isNotEmpty()) {
                    sb.append(text)
                    if (text.last().code <= 0x2E7F) sb.append(' ') // 英語などは空白でつなぐ
                }
            } finally {
                stream.release()
            }
        }
        return sb.toString().trim()
    }
}
