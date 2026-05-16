# AI Video Studio

AIキャラクターのセリフ生成・TTS音声生成・アバター口パク付きプレビュー・MP4書き出しを行うローカル動画生成アプリ。

## プロジェクト概要

授業動画・紹介動画などのキャラクター対話動画を生成するスタジオ。Gemini LLMで台本を生成し、Gemini TTSで音声を合成、broadcast.htmlでプレビュー、Playwright + FFmpegでMP4に書き出す。

## 主要コンポーネント

- **テキスト生成** - LLMによる授業スクリプト・ナレーション生成
- **音声合成** - TTS（Text-to-Speech）によるキャラクター音声生成（Gemini 2.5 Flash TTS）
- **動画プレビュー** - `broadcast.html` で字幕・VRMアバター・口パクをリアルタイム確認
- **MP4書き出し** - Playwright で broadcast.html を録画、WAV を合成して FFmpeg でMP4エンコード（`exports/`）
- **レイアウト編集** - `/broadcast` でドラッグ＆リサイズによる動画画面レイアウト調整（常時編集可能）

## 開発ルール

- **プラン承認 ≠ 実装開始**: プランが承認されても、ユーザーが明示的に「実装して」「進めて」と指示するまでコードを書かないこと。プラン承認後は指示を待つ
- 言語: Python
- コミットメッセージ: 日本語可
- コード内コメント: 日本語可
- ドキュメント: 日本語
- **コミット前に必ずTODO.mdとDONE.mdを更新すること（最優先ルール）**
  - 実装した機能・修正したバグはDONE.mdに追加
  - 完了したタスクはTODO.mdから削除（`[x]`を残さない）
  - 新たに見つかった課題はTODO.mdに追加
- TODO.mdには未完了タスク（`[ ]`）と作業中タスク（`[>]`）のみを置く
- **バージョン更新**: 機能追加・大きな変更時は `VERSION` ファイルを更新する。基準は [docs/versioning.md](docs/versioning.md) を参照

## 管理画面UI（共通コンポーネントを使う）

管理画面（`static/index.html` + `static/js/admin/`）で確認・通知・入力を出すときは、ブラウザ標準の `confirm()` / `alert()` / `prompt()` ではなく、`static/js/admin/utils.js` の共通UIを使うこと。

- 確認ダイアログ: `await showConfirm(message, { title, okLabel, danger })` — `confirm()` の代わり。Promise<boolean> を返す
- 入力ダイアログ: `await showModal(message, { input, inputValue, textarea })` — `prompt()` の代わり。Promise<string|null>
- 成功通知: `showToast(message)` — 緑のトースト（`alert()` の代わり）
- エラー通知: `showToast(message, 'error')` — 赤のトースト（`alert()` の代わり）

理由: デザインの一貫性、モーダルのキーバインド（Enter/Esc）、他のトーストとの重なり制御、Promise化で `await` フローが書けること。ブラウザネイティブの `confirm/alert/prompt` はUIから浮くうえ、タブ内のフローを途切れさせるので使わない。

例外: 配信画面（`static/broadcast.html`）など共通UIを読み込んでいないページ、あるいは開発時の一時デバッグ用途のみ許容。

## リソース管理

- リソース（画像・VRMモデル・音声・動画）は `resources/` 配下で一元管理
- 詳細は [docs/resource-management.md](docs/resource-management.md) を参照

## ドキュメント

- `docs/` 配下のMarkdownがGitHub Pages（MkDocs + material）で自動公開される
- mainブランチへのpush時に `.github/workflows/deploy-pages.yml` で自動ビルド・デプロイ
- 公開URL: https://ryo-mk318.github.io/ai-video-studio/ （予定）

## ディレクトリ構成

```
ai-video-studio/
├── .github/workflows/
│   └── deploy-pages.yml     # GitHub Pages自動デプロイ
├── docs/                     # ドキュメント（GitHub Pagesで公開）
│   ├── assets/images/        # 画像素材（OGP等）
│   ├── overrides/            # MkDocsテーマオーバーライド
│   ├── index.md              # トップページ
│   ├── speech-generation-flow.md # 発話生成フロー（授業モード）
│   ├── avatar-research.md   # アバター表示調査
│   ├── 3d-model-research.md # 3Dモデル調査
│   └── vrm-conversion-log.md # VRM変換作業ログ
├── src/                      # ソースコード
│   ├── scene_config.py       # 設定の定義（scenes.jsonから読み込み）
│   ├── tts.py                # TTS音声合成（Gemini 2.5 Flash TTS）
│   ├── tts_pregenerate.py    # セクション単位のTTS並列事前生成
│   ├── ai_responder.py       # AI応答生成（キャラクター設定・プロンプト組み立て）
│   ├── speech_pipeline.py    # TTS→リップシンク→ブラウザ再生パイプライン
│   ├── lesson_generator/     # 授業スクリプト生成（パッケージ）
│   │   ├── extractor.py     # テキスト抽出（画像/URL解析）
│   │   ├── utils.py         # 共有ユーティリティ（キャラクター情報・プロンプト構築）
│   │   └── improver.py      # セクション改善・品質評価
│   ├── lesson_runner.py      # TTSキャッシュユーティリティ（パス解決・キャッシュ管理）
│   ├── db/                   # データベース管理（SQLite）
│   ├── character_manager.py  # キャラクター設定管理
│   ├── prompt_builder.py     # システムプロンプト構築（言語モード対応）
│   ├── lipsync.py            # 振幅解析（口パク用）
│   ├── se_resolver.py        # カテゴリ別SE解決
│   ├── json_utils.py         # LLM出力JSON解析
│   ├── gemini_client.py      # Gemini APIクライアント
│   ├── audio_utils.py        # 音声ユーティリティ
│   └── wsl_path.py           # WSLパスユーティリティ
├── scripts/                  # 実行スクリプト
│   ├── web.py                # FastAPI Webアプリ
│   ├── state.py              # 共有状態（WebSocket broadcast）
│   ├── routes/               # ルートモジュール
│   │   ├── avatar.py         # アバター発話・TTS制御
│   │   ├── bgm.py            # BGM管理
│   │   ├── character.py      # キャラクターCRUD
│   │   ├── files.py          # ファイル管理
│   │   ├── items.py          # broadcast_items管理
│   │   ├── overlay.py        # オーバーレイ・カスタムテキスト
│   │   ├── prompts.py        # プロンプト管理
│   │   ├── se.py             # SE管理
│   │   ├── teacher.py        # 授業コンテンツCRUD・TTS生成
│   │   └── video.py          # 動画書き出し
│   ├── video_export.py       # MP4書き出しパイプライン（Playwright + FFmpeg）
│   ├── convert_to_vrm.py     # FBX→VRM変換（Blenderスクリプト）
│   └── fix_vrm_mtoon.py      # VRM MToonシェーダ修正
├── static/                   # Webインターフェース静的ファイル
│   ├── broadcast.html        # 動画プレビュー画面（overlay+audio+VRMアバター統合）
│   └── index.html            # 管理画面UI
├── resources/                # リソース（画像・モデル・音声・動画）
│   ├── images/
│   ├── vrm/                  # VRMモデル
│   ├── audio/
│   └── video/
├── exports/                  # 書き出し済みMP4
├── tests/                    # pytestテスト
│   ├── conftest.py           # 共通フィクスチャ（test_db, api_client, mock_gemini）
│   ├── test_db.py            # DB CRUD テスト
│   ├── test_ai_responder.py  # AI応答生成テスト
│   ├── test_api_*.py         # APIエンドポイントテスト
│   └── ...                   # 各モジュールのユニットテスト
├── server.sh                 # Webサーバー起動（再起動ループ+PIDファイル管理+二重起動防止）
├── scenes.json               # 設定ファイル（オーバーレイ・音量・BGM・アバター設定）
├── mkdocs.yml                # MkDocs設定
├── requirements.txt          # Python依存パッケージ
├── .env.example              # 環境変数テンプレート
├── CLAUDE.md                 # このファイル
├── DONE.md                   # 完了タスク
├── TODO.md                   # タスク一覧
├── plans/                    # 作業プラン（詳細な実装計画）
├── prompts/                  # 授業生成プロンプト
├── LICENSE
└── README.md
```

※ プロジェクト進行に応じて更新する

## 作業プラン（plans/）

- 詳細な実装計画は `plans/` ディレクトリにMarkdownで保存する
- TODO.mdには1行サマリ + plansへのリンクを書く
- プランファイルには背景・方針・実装ステップ・リスク・ステータスを含める
- 完了したプランは `ステータス: 完了` に更新し、DONE.mdにも記録する

## キャラクター発話生成フロー（必読）

授業モードにおけるテキスト生成→TTS→再生の全フローは **[docs/speech-generation-flow.md](docs/speech-generation-flow.md)** に定義されている。

- **コードを変更する前に必ず参照すること** — 入力・プロンプト・出力・キャラ設定の使われ方が定義されている
- 発話に関わるコード変更は、このドキュメントのフローに従うこと
- フローを変更する場合は、ドキュメントも同時に更新すること

## LLM生成パイプラインの検証可能性（重要）

管理画面（教師モード等）では、**すべてのLLM呼び出しの入力と出力を切り詰めずに全文表示**すること。開発者が整合性を確認するためには、各ステップで何が入力され何が出力されたかを完全に追えなければならない。

- プロンプト（システム/ユーザー）は折りたたみ内に全文表示。切り詰めない
- LLM出力も全文表示。要約ではなく生データを見せる
- 前ステップの出力が次ステップの入力に含まれる場合、その関係を明示する
- UIが複雑になる場合は折りたたみ（details/summary）で対応し、展開すれば全データにアクセスできるようにする

## Webサーバー運用注意

- Webサーバーは `./server.sh` で起動（`.env` の `WEB_PORT` を自動読み込み、デフォルト8080）
- **二重起動防止**: `server.sh` は起動時に既存プロセスをPIDファイル＋ポート使用チェックで自動停止する
- **`--reload` は使わない**。コード変更後はサーバーを手動で再起動すること

## ブラウザログ（必読）

ブラウザ側の `console.log` / `console.warn` / `console.error` および uncaught error / unhandled rejection は、すべて自動的にサーバーへ転送され `jslog.txt`（プロジェクトルート）に追記される。Claude Code は Read/Grep/Bash で確認すること。

- **転送スクリプト**: `static/js/lib/console-forwarder.js`（`index.html` と `broadcast.html` の最初の `<script>` で読み込み済み）
- **エンドポイント**: `POST /api/debug/jslog` → `jslog.txt` に追記（`scripts/routes/overlay.py`）
- **行フォーマット**: `HH:MM:SS.SSS [page] [LEVEL] message`（page = `admin` / `broadcast` / パス、LEVEL = `LOG`/`WARN`/`ERR`/`UNCAUGHT`/`UNHANDLED_REJECTION`）

### ルール
- **ブラウザ側のデバッグでは `console.log` を使う**（独自に `fetch('/api/debug/jslog', ...)` する必要はない）
- 何かを `console.log` した時点で、Claude Code は `tail -n 100 jslog.txt` や `grep ... jslog.txt` で内容を読める
- ユーザーに「ブラウザのコンソールを開いて貼り付けて」と頼む前に、まず `jslog.txt` を確認すること
- ブラウザリロード後の挙動を調べるときは、先に `> jslog.txt` で空にしてからユーザーに再現してもらうとノイズが減る
- `jslog.txt` は `.gitignore` 済み・無制限に追記される。肥大化したら手動で truncate する

## 音声アーキテクチャ

- **broadcast.html** が音声再生を統合管理（WebSocket `/ws/broadcast` で全イベント受信）
- **音量制御**: broadcast.html内のJavaScriptで `master × tts` / `master × bgm × 曲音量` を計算
- **保存先**: マスター・TTS・BGM音量 → SQLite DB（`volume.*`キー）、デフォルト → `scenes.json` の `audio_volumes`、曲別音量 → SQLite DB

## 授業再生の「間」

dialogue 間 / セクション間 / クイズ解答前の wait などの「間」は **`scenes.json` の `lesson_timings`** で一元管理する（`inter_dialogue_gap_ms` / `section_wait_sec`（type別マップ）/ `question_answer_wait_sec`）。scenes.json を編集すれば**サーバー再起動なしで次回 TTS 再生から反映**される。授業 JSON / DB の `wait_seconds` は読み捨てなので、生成プロンプトでも `wait_seconds` は出さない。

## 授業生成コマンド

管理画面からコピーされる `授業生成「#ID 名前 (Nソース)」` 形式のプロンプトを受け取ったら、`prompts/lesson_generate.md` のワークフローに従って授業スクリプトを生成すること。

例: `授業生成「#175 English 1-1 (2ソース)」` → 授業ID 175の教材画像を読み取り、スクリプトを生成してAPIでインポート。

### シリーズ別の素材・試聴チェックリスト

特定シリーズ向けに専用の素材メモ・試聴チェックリストが存在する場合は、`prompts/lesson_generate.md` の前にそちらを参照すること。素材メモはdialogues生成の元ネタ、試聴チェックリストは生成後の確認観点を定義している。

- **バイブコーダーセキュリティ講座（`vibe_coding` カテゴリ / lesson_id 100〜109）**
  - 全体プラン: `plans/vibe-coder-security-lesson.md`（シリーズ構成・対象視聴者・トーン）
  - 各lesson素材: `plans/vibe-coder-security/lesson-N-source.md`（ゴール・学習者像・dialogues素材）
  - 試聴チェックリスト: `plans/vibe-coder-security/lesson-N-audition.md`（誤読・言語タグ漏れ等の観点）

## テスト

### 実行方法
```bash
python3 -m pytest tests/ -q -m "not slow"   # 通常実行（slowを除外、5〜6分）— 開発中はこれ
python3 -m pytest tests/ -q                 # フル実行（slow含む、9〜10分）— コミット前/CI
python3 -m pytest tests/ -q -m "slow"       # slowのみ（lesson_runner / speech_pipeline 一部）
python3 -m pytest tests/test_db.py          # 特定ファイルのみ
```

- `-m "not slow"` と `-m "slow"` は pytest マーカーで切り替える（`pytest.ini` で登録済み）。`@pytest.mark.slow` は実時間待ちが大きい少数のテストにだけ付ける運用
- 「60秒以内」という目標は TestClient のstartup/lifespan コスト（1件あたり 0.5〜1s 帯）の積み上げで非現実的。**`-m "not slow"` で 5〜6 分台を維持できること**を実運用の基準とする

### テスト構成（`tests/`）

#### 共通
| ファイル | 対象 | 備考 |
|---------|------|------|
| `conftest.py` | 共通フィクスチャ | `test_db`(インメモリSQLite), `api_client`(FastAPI TestClient), `mock_gemini`, `mock_env` |

#### `src/` 配下
| ファイル | 対象 | 備考 |
|---------|------|------|
| `test_db.py` | `src/db/` パッケージ | テーブル作成・全CRUD関数のテスト |
| `test_ai_responder.py` | `src/ai_responder.py` | AI応答生成・会話履歴・ユーザーメモ（キャラ管理は test_character_manager に分離済み） |
| `test_character_manager.py` | `src/character_manager.py` | キャラDB操作・キャッシュ・seed / migrate / tts_config |
| `test_prompt_builder.py` | `src/prompt_builder.py` | 言語モード・システムプロンプト構築・ai_responder との境界検証 |
| `test_speech_pipeline.py` | `src/speech_pipeline.py` | TTS・リップシンク・オーバーレイ・感情連動 |
| `test_tts.py` | `src/tts.py` | 言語タグ変換・TTSスタイル |
| `test_tts_pregenerate.py` | `src/tts_pregenerate.py` | セクション単位のTTS並列事前生成・リトライ |
| `test_scene_config.py` | `src/scene_config.py` | 設定読み書き |
| `test_wsl_path.py` | `src/wsl_path.py` | WSLパス変換・IP取得（Mac環境で4件失敗、WSL2専用） |
| `test_json_utils.py` | `src/json_utils.py` | `parse_llm_json`（コードブロック剥がし・壊れJSON修復） |
| `test_se_resolver.py` | `src/se_resolver.py` | カテゴリ別SE解決 |
| `test_lipsync.py` | `src/lipsync.py` | 振幅解析 |
| `test_lesson_runner.py` | `src/lesson_runner.py` | TTSキャッシュパス解決・キャッシュ管理 |
| `test_lesson_improver.py` | `src/lesson_generator/improver.py` | セクション改善・品質評価・プロンプト編集 |
| `test_lesson_extractor.py` | `src/lesson_generator/extractor.py` | 画像・URLテキスト抽出 |
| `test_lesson_utils.py` | `src/lesson_generator/utils.py` | 共有ユーティリティ（キャラ情報・プロンプト整形） |

#### `scripts/` 配下
| ファイル | 対象 | 備考 |
|---------|------|------|
| `test_api_avatar.py` | `scripts/routes/avatar.py` | 発話・TTSテスト・会話デモ |
| `test_api_bgm.py` | `scripts/routes/bgm.py` | BGM一覧/再生/停止/音量/削除/YouTube取り込み |
| `test_api_character.py` | `scripts/routes/character.py` | キャラCRUD・言語モード |
| `test_api_custom_text.py` | `scripts/routes/overlay.py` のカスタムテキストAPI | `/api/overlay/custom-texts` |
| `test_api_files.py` | `scripts/routes/files.py` | ファイル一覧・アップロード・選択・削除 |
| `test_api_items.py` | `scripts/routes/overlay.py` + `src/db` の broadcast_items | テーブルCRUD＋API両方 |
| `test_api_prompts.py` | `scripts/routes/prompts.py` | プロンプト一覧/取得/編集/AI差分編集 |
| `test_api_se.py` | `scripts/routes/se.py` | SE一覧・アップロード |
| `test_api_teacher.py` | `scripts/routes/teacher.py` | コンテンツCRUD・JSONインポート・TTS生成 |
| `test_overlay.py` | `scripts/routes/overlay.py` | TODOパース・ブロードキャスト |

#### パターン検証系（再発防止ガード）
| ファイル | 対象 | 備考 |
|---------|------|------|
| `test_broadcast_patterns.py` | `static/broadcast.html` + `static/js/broadcast/*` | アイテム共通化（ITEM_REGISTRY/applyCommonStyle/data-editable）の再発防止 |

### テスト規約
- **新しいDB関数を追加したら `test_db.py` にテストを追加すること**
- **新しいAPIエンドポイントを追加したら対応する `test_api_*.py` にテストを追加すること**
- 実時間待ちが発生するテストは `@pytest.mark.slow` を付け、通常実行（`-m "not slow"`）から外す
- フィクスチャ `test_db` はインメモリSQLiteを使用（本番DBに影響しない）
- フィクスチャ `api_client` は全外部依存（Gemini/WebSocket）をモック化

## 機能変更時の必須チェック（リグレッション防止）

**コードを変更したら、以下を必ず確認すること。**

### 1. テスト実行
```bash
python3 -m pytest tests/ -q -m "not slow"   # 通常実行（開発中）
python3 -m pytest tests/ -q                 # フル実行（コミット前/CI）
```

### 2. サーバー起動確認
```bash
curl -s http://localhost:$WEB_PORT/api/status  # サーバーが応答するか
curl -s http://localhost:$WEB_PORT/api/todo    # TODOが返るか
```

### 3. 壊れやすいポイント（要注意）
- **broadcast.html**: CSS/JSの変更でTODOパネルの表示が消えることがある
- **uvicorn再起動**: `--port` を `WEB_PORT` と一致させること

### チェック対象の全機能一覧
| 機能 | 確認方法 |
|------|----------|
| TODO表示 | 動画プレビュー画面にTODOリストが表示される |
| 情報パネル | 左上にACTIVITYパネルが表示される（汎用ログ） |
| 字幕表示 | TTS再生時に下部に字幕が出る |
| TTS音声 | broadcast.html経由で音声が再生される |
| アバター表示 | 動画プレビュー画面にアバターが表示される |
| レイアウト編集 | `/broadcast` でドラッグ＆リサイズ→保存→動画画面に反映（常時編集可能） |
| WebSocket接続 | broadcast.htmlがWebSocketで接続している |
| MP4書き出し | 管理画面「MP4書き出し」→ `exports/` に動画が生成される |

## メモリ（実装記録）

- 実装した機能は `.claude/projects/-Users-ryoya-Documents----Twitch-cast-ai-twitch-cast/memory/` に記録する
- **機能を追加・変更・削除したら、必ず対応するメモリファイルも更新すること**
- メモリファイルの一覧:
  - `MEMORY.md` - インデックス・主要パターン・ユーザー設定
  - `overlay.md` - オーバーレイのパネル構成・WebSocketイベント・音声再生
  - `avatar.md` - アバター制御・idle animation・耳ぴくぴく・感情BlendShape
  - `tts-audio.md` - TTS設定・音声再生フロー
  - `api-endpoints.md` - 全APIエンドポイント一覧
  - `scene-config.md` - scenes.json構造
- セッションをまたいでも実装が消えないよう、これらのメモリを参照してから作業すること
- 新しいファイルや機能を作る前に、既に実装済みでないかメモリを確認すること
