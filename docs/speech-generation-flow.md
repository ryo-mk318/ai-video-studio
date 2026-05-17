# キャラクター発話生成フロー

キャラクターが発話するすべてのモードにおけるテキスト生成 → TTS音声生成 → 再生の流れを定義する。
**コードを変更する前に必ず参照すること。**

## 授業の構造

授業（lesson）は複数の **セクション（section）** で構成される。
各セクションには **display_text**（動画画面に表示する教材テキスト）と、複数の **dialogues**（先生と生徒の対話）が含まれる。

```
授業（lesson）
├── セクション 1: introduction
│   ├── display_text: 画面に表示する教材テキスト
│   └── dialogues（対話）:
│       ├── [0] teacher: 「みんな、いらっしゃい！今日のテーマは英語の挨拶だよ！」
│       ├── [1] teacher: 「How are you?って聞かれたら、いつもどう答えてる？」
│       ├── [2] student: 「私、正直に答えちゃってました！」
│       └── [3] teacher: 「実はそれ、文化の違いなんだよね」
├── セクション 2: explanation
│   ├── display_text: 画面に表示する教材テキスト
│   └── dialogues（対話）: ...
└── セクション N: summary
    └── dialogues（対話）: ...
```

- **display_text** は視聴者が動画画面で見る唯一の視覚情報（例文・比較表・クイズ選択肢など）
- **dialogues** の各エントリは `{speaker, content, tts_text, emotion}` を持つ
- セクションの `section_type` は introduction / explanation / example / question / summary のいずれか

---

## 全体像

```mermaid
flowchart LR
    subgraph 入力
        A[教材画像/URL]
        B[直接テキスト指定]
    end

    subgraph モード
        C[授業モード]
        D[直接発話 API]
    end

    subgraph パイプライン
        E[TTS音声生成\nGemini TTS]
        F[ブラウザ再生\nbroadcast.html]
        G[字幕 + リップシンク]
    end

    A --> C
    B --> D
    C --> E
    D --> E
    E --> F
    F --> G
```

---

## キャラクター設定

各キャラクターは以下の設定を持つ。DBの `characters` テーブルの `config` JSON カラムに保存。
`self_note` と `persona` は別テーブル（`character_memory`）で管理される。

| 設定 | 用途 | 例（ちょビ） | 例（なるこ） |
|------|------|-------------|-------------|
| `system_prompt` | テキスト生成時の性格・話し方（日本語） | 好奇心旺盛、ツッコミ気質… | 元気な生徒、素直… |
| `system_prompt_en` | 英語版 | Curious, witty AI streamer… | Energetic student… |
| `system_prompt_bilingual` | バイリンガル版 | 日英混在の性格設定 | 日英混在の性格設定 |
| `rules` / `rules_en` / `rules_bilingual` | 応答ルール（言語別） | 1文40字以内 | 先生より短めに |
| `tts_voice` | TTS音声名 | Leda | Aoede |
| `tts_style` | TTS読み上げスタイル | にこにこ柔らかトーン | テンション高め |
| `tts_style_en` / `tts_style_bilingual` | 言語別スタイル | — | — |
| `emotions` | 使用可能な感情一覧 | joy, excited, surprise… | joy, surprise, thinking… |
| `emotion_blendshapes` | 感情→表情マッピング | joy→happy:1.0 | joy→happy:1.0 |
| `self_note` | 今日の記憶メモ（自動更新）※character_memory | 「今日はゲーム配信…」 | — |
| `persona` | 過去応答から抽出した性格特徴 ※character_memory | 「照れ屋でツッコミ好き」 | — |

### 言語モード別フィールド選択

`get_localized_field(config, field)`（`src/prompt_builder.py`）が言語モードに応じてフィールドを選択する:

| 言語モード | 選択されるフィールド | フォールバック |
|-----------|---------------------|--------------|
| 日本語（primary=ja） | `field`（例: `system_prompt`） | — |
| 英語（primary=en） | `field_en`（例: `system_prompt_en`） | `field` |
| バイリンガル（sub!=none） | `field_bilingual`（例: `system_prompt_bilingual`） | `field` |

---

## モード別フロー

---

### 1. 授業モード

教材画像/URLをもとに AI がスクリプトを自動生成し、TTS事前生成 → 授業再生 の流れで動画を生成する。

```mermaid
flowchart LR
    A[教材画像/URL] --> B[テキスト抽出\nStep 1]
    B --> C{スクリプト生成}
    C -->|AIで自動生成\nPOST /api/lessons/id/generate| D[generator.py\nGemini Vision]
    C -->|手動JSONインポート\nPOST /api/lessons/id/import-sections| E[JSON貼り付け]
    D --> F[sections DB保存\ngenerator=gemini]
    E --> F
    F --> G[TTS事前生成\nStep 3 / POST /tts-pregen]
    G --> H[授業再生\nStep 4]
    H --> I[MP4書き出し\nPlaywright + FFmpeg]
```

#### スクリプト生成（AI自動生成）

`src/lesson_generator/generator.py` の `generate_lesson_sections(lesson_id, lang)` が実行する:

1. `db.get_lesson_sources()` で教材画像パスを取得
2. 画像を `types.Part(inline_data=types.Blob(...))` として Gemini に渡す
3. `prompts/lesson_generate.md` のプロンプト + キャラクター情報を組み立て
4. Gemini でセクション JSON を生成
5. `_parse_json_response()` でパース・検証
6. `db.create_lesson_version()` + `db.add_lesson_section()` でDB保存
7. TTS事前生成を自動開始（`_start_tts_pregeneration()`）

バックグラウンド実行: `POST /api/lessons/{lesson_id}/generate` → `asyncio.create_task`
進捗確認: `GET /api/lessons/{lesson_id}/generate-status`

ファイル: `src/lesson_generator/generator.py`、`scripts/routes/teacher.py`

#### TTS事前生成の詳細

`src/tts_pregenerate.py` が授業再生前に全発話の音声を一括生成する（`POST /api/lessons/{id}/tts-pregen`）。

**対話モード**（student キャラが設定されている場合）:

- 各 dialogue ごとに `synthesize(tts_text, cached_path, voice=voice, style=style)`
- ファイル名: `section_{oi:02d}_dlg_{di:02d}.wav`
- voice/style は各 speaker のキャラ設定から取得（`cfg.get("tts_voice")`）

**単話者モード**（student キャラ未設定時のフォールバック）:

- content/tts_text を文分割 → パートごとに `synthesize()`
- ファイル名: `section_{oi:02d}_part_{pi:02d}.wav`

**キャッシュパス**:

```
resources/audio/lessons/{lesson_id}/{lang}/{generator}/v{version_number}/
```

ファイル: `src/lesson_runner.py`（`_cache_path`、`_dlg_cache_path`）、`scripts/routes/teacher.py`

#### 授業再生（LessonRunner）

各セクションを順次再生する。対話モードでは対話ごとに:

1. TTS キャッシュ（WAV）を読み込む（キャッシュミス時は `synthesize()` で動的生成）
2. `speech_pipeline.speak(wav_path=cached, voice, style, avatar_id)` を呼び出す
3. 次セクションへ進む前に `scenes.json` の `lesson_timings` に従って間を取る

**間（タイミング）の制御**: `scenes.json` の `lesson_timings` で一元管理。
DB/JSON の `wait_seconds` は使わない（サーバー再起動なしで `scenes.json` 変更だけで反映）。

**キャラ個性の反映度: ★★★★★**

- テキスト: Gemini または手動でキャラ設定を参照して生成 ✓
- 声: キャラ固有の voice/style ✓
- 表情: キャラの emotion_blendshapes ✓

---

### 2. 直接発話 API

`POST /api/avatar/speak` で外部から直接テキストを指定してアバターに発話させる。

```
APIリクエスト {text: "こんにちは！", voice: "Leda"（任意）, style: "..."（任意）}
  │
  ▼
speech_pipeline.speak(
  text,
  voice    = char.tts_voice,  ← キャラ設定（パラメータで上書き可能）
  style    = char.tts_style,
  tts_text = 言語タグ付きテキスト,
  avatar_id = "teacher"/"student",
)
  │
  ▼
（TTS生成 → ブラウザ再生 → 字幕・リップシンク）
```

**キャラ個性の反映度: ★★★☆☆**

- テキスト: 外部から直接指定（AI生成なし）
- 声: キャラ固有の voice/style ✓（パラメータで上書き可能）

ファイル: `scripts/routes/avatar.py`（`avatar_speak`）

---

## 共通再生パイプライン

すべてのモードが最終的に通る経路。`speech_pipeline.py` の `speak()` / `_speak_impl()` が実装する。

```mermaid
flowchart TB
    A["speak(text, voice, style, wav_path, ...)"] --> B{wav_path あり?}
    B -->|Yes| C[事前生成WAV読み込み]
    B -->|No| D["TTS生成\nsynthesize(tts_text, voice, style)\n→ WAV 16-bit mono 24kHz"]
    C --> E
    D --> E["素材準備（並行）\n・リップシンク振幅解析 analyze_amplitude()\n・音声長取得 wave.open()"]
    E --> F["ブラウザ再生\n_play_audio_in_browser()\nWebSocket play_audio → broadcast.html"]
    F --> G["字幕発火\nWebSocket comment\n（subtitle あり時のみ）"]
    G --> H["リップシンク発火\nWebSocket lipsync {autostart:true}"]
    H --> I["asyncio.sleep(duration + 0.1)"]
    I --> J["リップシンク停止\nWebSocket lipsync_stop"]
    J --> K["クリーンアップ\n（キャッシュ済みWAVは保持）"]
```

**感情BlendShapeの適用**: `apply_emotion()` は `speak()` の呼び出し元（lesson_runner）が `speak()` の前後で個別に呼び出す。speak前に感情適用 → speak → speak後に neutral リセット、のパターン。

**事前生成WAVの先読み**: 授業モードでは LessonRunner が各 dialogue 再生中に次の dialogue の WAV パスを参照できるため、実質的に先読みが成立している（TTS事前生成が完了している前提）。

**ジェスチャー連動**: `apply_emotion()` は `gesture` パラメータを受け取る（省略可）。未指定の場合、`EMOTION_GESTURES` マッピングから感情に対応するジェスチャーが自動選択される:

| emotion | gesture |
|---------|---------|
| joy | nod |
| surprise | surprise |
| thinking | head_tilt |
| excited | happy_bounce |
| sad | sad_droop |
| grateful | bow |

ジェスチャーが決定された場合、BlendShapeイベントに `gesture` フィールドが追加されて broadcast.html に送信される。

ファイル: `src/speech_pipeline.py`（`speak`、`_speak_impl`、`apply_emotion`、`_play_audio_in_browser`）

---

## キャラ個性の反映度まとめ

| モード | テキスト生成 | voice/style | emotion | 言語対応 | 個性度 |
|--------|-------------|-------------|---------|---------|--------|
| 授業スクリプト（AI生成） | Gemini がキャラ設定参照 | ✓ | ✓ | ✓ | ★★★★★ |
| 授業スクリプト（手動） | ユーザーが直接記述 | ✓ | ✓ | ✓ | ★★★☆☆ |
| 直接発話 API | 外部から指定（AI生成なし） | ✓ | ✓ | — | ★★★☆☆ |

---

## 環境変数一覧（モデル選択）

各LLM呼び出しで使用するモデルは環境変数で切替可能。

| 環境変数 | 用途 | デフォルト値 | 使用箇所 |
|---------|------|------------|---------|
| `GEMINI_CHAT_MODEL` | 授業スクリプト生成・テキスト抽出・改善・AI直接発話・プロンプトAI編集 | `gemini-3-flash-preview` | `src/lesson_generator/utils.py`、`src/ai_responder.py`、`scripts/routes/prompts.py` |
| `GEMINI_TTS_MODEL` | TTS音声合成 | `gemini-2.5-flash-preview-tts` | `src/tts.py`（`generate_audio`） |
| `TTS_VOICE` | デフォルトTTS音声名（キャラ設定で上書き可） | `Kore` | `src/tts.py` |
| `TTS_STYLE` | デフォルトTTS読み上げスタイル（キャラ設定で上書き可） | `_get_tts_style()` | `src/tts.py` |
