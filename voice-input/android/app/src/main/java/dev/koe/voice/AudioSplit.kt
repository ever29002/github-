package dev.koe.voice

/** SenseVoice は長い音声で精度が落ちるので、無音に近い位置で区切る。 */
object AudioSplit {
    const val SAMPLE_RATE = 16000
    const val MAX_CHUNK_SEC = 28
    const val MIN_CHUNK_SEC = 15

    fun split(samples: FloatArray, sr: Int = SAMPLE_RATE): List<FloatArray> {
        val maxN = MAX_CHUNK_SEC * sr
        val minN = MIN_CHUNK_SEC * sr
        val win = (0.3 * sr).toInt()
        val chunks = ArrayList<FloatArray>()
        var start = 0
        while (samples.size - start > maxN) {
            var bestEnergy = Double.MAX_VALUE
            var bestOffset = minN
            var offset = minN
            while (offset + win <= maxN) {
                var e = 0.0
                for (i in start + offset until start + offset + win) e += samples[i] * samples[i]
                if (e < bestEnergy) {
                    bestEnergy = e
                    bestOffset = offset
                }
                offset += win
            }
            val cut = start + bestOffset + win / 2
            chunks.add(samples.copyOfRange(start, cut))
            start = cut
        }
        if (start < samples.size) chunks.add(samples.copyOfRange(start, samples.size))
        return chunks
    }
}
