package dev.koe.voice

import android.content.Context
import org.apache.commons.compress.archivers.tar.TarArchiveInputStream
import org.apache.commons.compress.compressors.bzip2.BZip2CompressorInputStream
import java.io.BufferedInputStream
import java.io.File
import java.io.FilterInputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

/** 音声モデル (SenseVoice int8) を初回だけ取得して、アプリ内ストレージに置く。 */
object ModelStore {
    private const val NAME = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
    private const val URL_STR = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$NAME.tar.bz2"
    const val MODEL_FILE = "model.int8.onnx"
    const val TOKENS_FILE = "tokens.txt"

    @Volatile var downloading = false
        private set
    @Volatile var percent = 0
        private set
    @Volatile var error: String? = null
        private set

    fun dir(ctx: Context) = File(ctx.filesDir, "model")

    fun isReady(ctx: Context): Boolean {
        val d = dir(ctx)
        return File(d, ".ready").exists() && File(d, MODEL_FILE).exists() && File(d, TOKENS_FILE).exists()
    }

    @Synchronized
    fun startDownload(ctx: Context) {
        if (downloading || isReady(ctx)) return
        downloading = true
        percent = 0
        error = null
        val app = ctx.applicationContext
        thread(name = "koe-model-download") {
            try {
                download(app)
            } catch (e: Exception) {
                error = e.message ?: e.javaClass.simpleName
            } finally {
                downloading = false
            }
        }
    }

    private fun download(ctx: Context) {
        val tmp = File(ctx.filesDir, "model.tmp")
        tmp.deleteRecursively()
        tmp.mkdirs()
        val conn = URL(URL_STR).openConnection() as HttpURLConnection
        conn.connectTimeout = 30_000
        conn.readTimeout = 60_000
        try {
            if (conn.responseCode != 200) throw IOException("HTTP ${conn.responseCode}")
            val total = conn.contentLengthLong
            var done = 0L
            val counting = object : FilterInputStream(conn.inputStream) {
                override fun read(): Int = super.read().also { if (it >= 0) count(1) }
                override fun read(b: ByteArray, off: Int, len: Int): Int =
                    super.read(b, off, len).also { if (it > 0) count(it) }

                private fun count(n: Int) {
                    done += n
                    if (total > 0) percent = (done * 100 / total).toInt()
                }
            }
            TarArchiveInputStream(BZip2CompressorInputStream(BufferedInputStream(counting, 1 shl 16))).use { tar ->
                while (true) {
                    val entry = tar.nextEntry ?: break
                    val name = entry.name.substringAfterLast('/')
                    if (!entry.isDirectory && (name == MODEL_FILE || name == TOKENS_FILE)) {
                        File(tmp, name).outputStream().use { tar.copyTo(it, 1 shl 16) }
                    }
                }
            }
        } finally {
            conn.disconnect()
        }
        if (!File(tmp, MODEL_FILE).exists() || !File(tmp, TOKENS_FILE).exists()) {
            throw IOException("モデルのファイルが揃いませんでした")
        }
        val target = dir(ctx)
        target.deleteRecursively()
        if (!tmp.renameTo(target)) throw IOException("モデルを保存できませんでした")
        File(target, ".ready").writeText("ok")
        percent = 100
    }
}
