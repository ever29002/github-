# Koe — ローカルで動く音声入力

話した内容を、いま文字を打っている場所へそのまま入力するアプリです。音声認識は端末の中だけで行い、音声や文章を外部へ送りません。ネットワークを使うのは、初回に音声モデル (約160MB) を取得するときだけです。

- **Windows**: ホットキーを押している間だけ録音し、離すとカーソル位置へ入力します。
- **Android**: 音声入力専用のキーボードです。マイクをタップして話し、もう一度タップすると入力します。

認識エンジンは [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) の SenseVoice (日本語・英語・中国語・韓国語・広東語) です。句読点は自動で付き、「えーと」「あのー」などのフィラーは取り除きます。

## Windows

### 使い方

1. [Python 3.10 以降](https://www.python.org/downloads/) を入れます。
2. `windows\setup.bat` を実行します。必要なライブラリと音声モデルを取得し、サンプル音声で動作を確認します。
3. `windows\run.bat` で起動します。画面下に「準備完了」と出たら使えます。

| 操作 | 動き |
| --- | --- |
| 右Ctrl を押し続ける | 押している間だけ録音し、離すと入力 |
| 右Ctrl を短く1回押す | 録音を続け、もう一度押すと入力 (長文向け) |
| タスクトレイのアイコン | 設定ファイルを開く / 終了 |

GitHub Actions の `voice-input` ワークフローが作る `Koe-windows` には、Python なしで動く `Koe.exe` が入っています。

### 設定

`%LOCALAPPDATA%\Koe\config.json` を編集して再起動します。

| 項目 | 既定値 | 内容 |
| --- | --- | --- |
| `hotkey` | `ctrl_r` | 録音キー。`alt_r` `f9` `pause` `insert` など |
| `language` | `ja` | `ja` `en` `zh` `ko` `yue` `auto` |
| `input_device` | `null` | マイクの番号。`python -m koe --devices` で一覧 |
| `remove_fillers` | `true` | フィラーを取り除く |
| `replacements` | `{}` | 置換辞書。例 `{"クロード": "Claude"}` |
| `restore_clipboard` | `true` | 入力後にクリップボードを元へ戻す |
| `llm.enabled` | `false` | ローカルLLMで言い直しや重複も整える |

`llm.enabled` を `true` にすると、PC上の [Ollama](https://ollama.com/) (`llm.model`、既定は `gemma3:4b`) で文章を整えます。Ollama が動いていないときは、整形せずにそのまま入力します。

管理者権限で動いているアプリへ入力するには、Koe も管理者として起動する必要があります。

## Android

Android 8.0 以降、64bit ARM の端末で動きます。

1. APK を入れます。GitHub Actions の `voice-input` ワークフローが作る `Koe-android` か、下の手順でビルドしたものを使います。
2. アプリを開き、画面の順に「マイクを許可」「音声モデルをダウンロード」「キーボードを有効にする」を済ませます。
3. 文字を入力する画面でキーボードを Koe に切り替え、マイクをタップして話します。

キーボードには「、」「。」、スペース、削除、改行と、元のキーボードへ戻るキー (⌨) があります。

### ビルド

```
cd android
./gradlew assembleDebug
```

`app/build/outputs/apk/debug/app-debug.apk` ができます。認識ライブラリ (約58MB) はビルド時に sherpa-onnx の公式リリースから取得します。

## 開発

```
cd windows && pip install -r requirements.txt pytest && python -m pytest tests
cd android && ./gradlew testDebugUnitTest
```

`python -m koe --file 音声.wav` で、WAVファイルを認識して整形前後の文章を確認できます。
