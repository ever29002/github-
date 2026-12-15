package dev.koe.voice

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class CoreTest {
    @Test
    fun removesFillers() {
        assertEquals("今日は会議があります。", TextCleaner.clean("えーと、今日は会議があります。"))
        assertEquals("明日でお願いします。", TextCleaner.clean("えー、あのー、明日でお願いします。"))
        assertEquals("了解です。次に進みます。", TextCleaner.clean("了解です。えっと、次に進みます。"))
        assertEquals("すみません。", TextCleaner.clean("あの、すみません。"))
        assertEquals("", TextCleaner.clean("えーと、"))
        assertEquals("I think, we should go.", TextCleaner.clean("Um, I think, uh, we should go."))
    }

    @Test
    fun keepsRealWords() {
        for (s in listOf("あの人に聞いてください。", "ええ、そうです。", "まあまあの出来です。", "絵を描きました。", "あー言えばこう言う。", "The umbrella is here.")) {
            assertEquals(s, TextCleaner.clean(s))
        }
    }

    @Test
    fun splitsLongAudioAtSilence() {
        val sr = AudioSplit.SAMPLE_RATE
        val rnd = Random(0)
        val audio = FloatArray(70 * sr) { rnd.nextFloat() - 0.5f }
        for (i in 20 * sr until 21 * sr) audio[i] = 0f
        val chunks = AudioSplit.split(audio)
        assertEquals(audio.size, chunks.sumOf { it.size })
        assertTrue(chunks.all { it.size <= AudioSplit.MAX_CHUNK_SEC * sr })
        assertTrue(chunks[0].size in 20 * sr..21 * sr)
        assertEquals(1, AudioSplit.split(audio.copyOf(5 * sr)).size)
    }
}
