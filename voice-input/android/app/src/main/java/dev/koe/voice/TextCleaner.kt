package dev.koe.voice

/** 認識結果からフィラー (えーと、あのー など) を取り除く。Windows 版 cleanup.py と同じ規則。 */
object TextCleaner {
    // はっきりフィラーと分かる語は、文頭か句読点の直後なら常に消す
    private val jaStrong = Regex("""(^|[、。！？!?\s])(?:えーっと|えーと|えっとー*|ええと)[、,，]?\s*""")

    // 普通の語の一部になり得る音 (「あの人」「あー言えば」) は、直後が読点か文末のときだけ消す
    private val jaWeak =
        Regex("""(^|[、。！？!?\s])(?:えー+|あのー+|あのう|あの|うーん+|んー+|あー+|まー+)(?:[、,，]\s*|$)""")
    private val en = Regex("""(^|[\s,.!?])(?:um+|uh+|erm+|hmm+)\b[,.]?\s*""", RegexOption.IGNORE_CASE)
    private val leading = Regex("""^[、,，。.\s]+""")
    private val spaces = Regex("""[ \t]{2,}""")

    fun clean(input: String): String {
        var text = input.trim()
        var prev: String
        do { // 連続するフィラー (「えー、あのー、」) を消し切る
            prev = text
            text = jaStrong.replace(text, "$1")
            text = jaWeak.replace(text, "$1")
            text = en.replace(text, "$1")
        } while (prev != text)
        text = leading.replace(text, "")
        text = spaces.replace(text, " ")
        return text.trim()
    }
}
