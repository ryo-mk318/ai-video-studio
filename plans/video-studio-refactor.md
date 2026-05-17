# 授業動画スタジオ化リファクタリング

ステータス: 完了（フェーズ1・2・3 すべて完了）

## 背景

このリポジトリは元々「全自動Twitch配信」プロジェクト（元作者: akiraak）。
作業ツリー（未コミット）で既に動画生成モードへの移行が大部分実装済み:

- `scripts/web.py` = 動画生成モード（Twitch/Git/配信の自動復旧なし、ルーターは9個のみ登録）
- `scripts/video_export.py` = MP4書き出しの完全パイプライン（Playwrightで `broadcast.html` を録画 + WAVマージ + FFmpeg合成）
- `scripts/routes/video.py` / `static/js/admin/videos.js` = 書き出しUI
- `static/index.html` = "AI Video Studio"（タブ: キャラクター / 画面デザイン / サウンド / 動画コンテンツ / 書き出し動画）

ユーザーの要望:
1. 配信の要素は一切いらない → **配信コードを完全削除**
2. 管理画面がかなり使いにくい → **ワークフロー中心のUIに作り替え**
3. スクリプト生成のClaude Codeコピペ往復をなくす → **アプリ内ワンクリック生成**

## リモート / push 方針（重要）

- 現状 `origin` は元作者の `https://github.com/akiraak/ai-twitch-cast`。**ここには push しない**
- ユーザー（ryo-mk318）が GitHub ウェブで**新規プライベートリポジトリ**を空作成し、
  URL を受領後に `origin` を差し替える（元URLは `upstream` として保持可）
- リモート差し替えまでは**ローカルコミットのみ**で進める（push は明示指示があるまで行わない）
- 元プロジェクトの LICENSE / クレジット表記を整理してから公開を検討

## 現状の最大の使いにくさ

授業動画を1本作るのに必要な手順:
1. コンテンツ作成・画像アップロード（管理画面）
2. `授業生成「#175 ...」` コマンドをコピー
3. **アプリを離れてClaude Codeに貼り付け → スクリプトJSON生成を待つ**
4. JSONをコピーして管理画面のテキストエリアに貼り戻す
5. TTS事前生成
6. MP4書き出し → ダウンロード

手順3-4がアプリ外依存。生成インフラ（`src/lesson_generator/` の extractor/improver、
`src/gemini_client.py`、`POST /api/lessons/{id}/import-sections`）は既にサーバー側に
あるので、`prompts/lesson_generate.md` のワークフローをサーバー関数として実装すれば
ワンクリック化できる。

---

## フェーズ1: 配信コードの削除

### 重要な構造的発見

配信モジュールは「死んだファイル」ではなく動画パイプラインの土台:
- `web.py → state.py → CommentReader(=state.reader)` が module-level で
  `TwitchChat`/`ClaudeWatcher`/`LessonRunner`/`SpeechPipeline` を import
- `LessonRunner`（授業再生＝動画生成に必須）が `CommentReader`（配信用）に**所有**され、
  `teacher.py` は `state.reader.lesson_runner` 経由で参照
- `speech_pipeline`/`lesson_runner` は `capture_client`/`stream_control`（C#アプリ通信）を
  関数内で遅延 import

→ 単純 `git rm` は `state.py` import を落としサーバー起動不能。**分離リファクタが必要**。

書き出しパイプライン本体（`video_export.py`/`tts_pregenerate.py`/`SpeechPipeline`/
`lesson_runner` のパスヘルパ）はモジュールレベルでは配信コードを引かないので、
分離後に削除可能。

### フェーズ1a: 安全削除（低リスク・先行コミット）

何からも live import されないことを確認済みのもの:
- `win-native-app/`（C#配信アプリ 436K）、`stream.sh`
- `claude-hooks/`（配信実況フック一式）、`scripts/setup-hooks.sh`
- 未参照ルート: `scripts/routes/` の `twitch.py`/`db_viewer.py`/`docs_viewer.py`/`recordings.py`/`avatar.py`
- `scripts/comment_reader.py`（スクリプト版・未 import）
- 対応テスト: `tests/test_api_avatar.py`/`test_api_docs_viewer.py`/`test_api_recordings.py`
- `scripts/web.py` の死にコード（未呼び出し確認済み）: `_restore_session` /
  `_speak_pending_commits` / `_notify_server_restart` / `/api/start` エンドポイント

完了基準: `pytest -q -m "not slow"` 緑 → 独立ローカルコミット

### フェーズ1b: 分離リファクタ（要注意・本体）

1. `LessonRunner` の所有を `CommentReader` → `state.py` 直下へ移す
   （`state.reader.lesson_runner` → `state.lesson_runner`）
2. `comment_reader.py`(src) から `TwitchChat`/`ClaudeWatcher` import 除去、
   動画用に必要な部分だけ残すか置換
3. `teacher.py`/`web.py`/`overlay.py` の `state.reader` 参照を新構造へ追従
4. `speech_pipeline`/`lesson_runner` の C#アプリ通信（capture_client/stream_control）を
   書き出しパスから切り離し
5. `src/`: `twitch_chat.py`/`twitch_api.py`/`git_watcher.py`/`claude_watcher.py` 削除
6. `scripts/routes/stream_control.py`/`capture.py`、`scripts/services/capture_client.py` 削除
7. `scripts/state.py` を動画生成に必要な分へ整理、`server.sh`/`scenes.json` の配信記述整理
8. 対応テスト削除（test_twitch_*, test_git_watcher, test_claude_watcher,
   test_comment_reader, test_capture_client, test_api_capture など）、conftest スタブ整理

### フェーズ1c: UI・ドキュメント

- `static/index.html`: 死んだタブ markup（`tab-db`/`tab-docs`/`tab-chat`/`tab-todo`/`tab-debug`）削除、
  未使用 admin JS（`todo.js` 等）整理
- `CLAUDE.md`/`README.md` を動画生成プロジェクトとして書き直し（配信・WSL2・C#・Twitch記述削除）
- `docs/` の配信関連整理

### 完了基準（フェーズ1全体）
- `python3 -m pytest tests/ -q -m "not slow"` がグリーン
- サーバー起動 → `/api/status` 応答 → 既存の授業書き出しが動く

---

## フェーズ2: アプリ内ワンクリック スクリプト生成

`prompts/lesson_generate.md` のStep1-6をサーバー側関数に移植。

### 実装
- `src/lesson_generator/generator.py`（新規）: `generate_lesson_sections(lesson_id, lang, ...)`
  - ソース画像/URLを読み取り（既存 `extractor.py` を流用）
  - キャラクター情報を取得（既存 `lesson_generator/utils.py`）
  - `prompts/lesson_generate.md` のプロンプト + 画像を Gemini に投げる（`gemini_client.get_client()` / `improver.py` と同じ呼び出し方）
  - 返ってきた sections JSON を `_parse_json_response` でパース・検証
- `scripts/routes/teacher.py`: `POST /api/lessons/{lesson_id}/generate`（バックグラウンド実行 + 進捗ステータス、TTS事前生成と同じ `_status` パターン）
  - 生成後、既存の import-sections ロジックを内部呼び出ししてDB保存
- `static/js/admin/teacher.js`: コピペ手順UI（`_buildImportArea`）を「スクリプト生成」ボタン + 進捗表示に置き換え。手動JSON貼り付けは折りたたみのフォールバックとして残す（LLM検証可能性ルールに従い、生成プロンプト/出力は全文表示）

### 完了基準
- 画像アップロード済みの授業で「生成」1クリック → セクションがDB保存され画面に表示
- 既存のバージョン管理（versions API）と整合

---

## フェーズ3: ワークフロー中心UIへの再構成

タブが「設定カテゴリ別」なのが使いにくさの根本。動画制作の自然な流れに沿わせる。

### 方針
- メインを **ステップ式ワークフロー**に: ① コンテンツ作成 → ② スクリプト生成 → ③ プレビュー/編集 → ④ TTS生成 → ⑤ 動画書き出し → ⑥ ダウンロード
- 1つの授業を選ぶと、その授業のステップ進行状況（どこまで完了したか）が一目でわかるUI
- キャラクター/画面デザイン/サウンドは「設定」としてサブに格納（毎回触らない）
- 配信時代の5層プロンプト（第2層ペルソナ・第4層視聴者メモ）は動画ナレーションに不要なので簡素化（要相談ポイント）

### 完了基準
- 新規ユーザーがマニュアルなしで1本書き出せる導線
- 全機能（キャラ設定・画面デザイン・サウンド・書き出し動画一覧）にアクセス可能

---

## リスク・確認ポイント

- **フェーズ3のUI再設計は範囲が大きい**。フェーズ1→2を先に完了・コミットし、フェーズ3は
  改めて画面設計を相談してから着手するのが安全
- 5層プロンプトの簡素化は破壊的。フェーズ3着手時に改めて確認する
- `broadcast.html` は動画レンダラーとして必須なので**触らない**（配信コード削除の巻き添えに注意）
- 各フェーズ完了時に CLAUDE.md の必須チェック（pytest + サーバー起動）を実施し、
  TODO.md / DONE.md / VERSION / メモリを更新してからコミット（push はしない）

## 進め方の提案

フェーズ1（削除）とフェーズ2（ワンクリック生成）をそれぞれ独立ローカルコミット。
フェーズ3は画面モックを相談してから着手。リモート差し替え後にまとめて push。
