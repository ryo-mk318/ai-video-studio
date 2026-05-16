# TODO

## 授業動画スタジオ化リファクタリング → [plans/video-studio-refactor.md](plans/video-studio-refactor.md)
- [>] フェーズ1b: 配信substrateの分離リファクタ
  - [ ] `LessonRunner` の所有を `CommentReader` → `state.py` 直下へ移す
  - [ ] `src/comment_reader.py` から `TwitchChat`/`ClaudeWatcher` import 除去
  - [ ] `teacher.py`/`web.py`/`overlay.py` の `state.reader` 参照を新構造へ追従
  - [ ] `speech_pipeline`/`lesson_runner` の C#アプリ通信（capture_client/stream_control）を書き出しパスから分離
  - [ ] `src/twitch_chat.py`/`twitch_api.py`/`git_watcher.py`/`claude_watcher.py` 削除
  - [ ] `scripts/routes/stream_control.py`/`capture.py`、`scripts/services/capture_client.py` 削除
  - [ ] 対応テスト削除（test_api_capture(42) / test_api_stream(11) / test_twitch_* / test_capture_client / test_git_watcher / test_claude_watcher / test_comment_reader）＋conftestスタブ整理
- [ ] フェーズ1c: UI・ドキュメント整理
  - [ ] `static/index.html` の死んだタブ markup（tab-db/tab-docs/tab-chat/tab-todo/tab-debug）削除、未使用 admin JS（todo.js等）整理
  - [ ] test_api_chat(3) / test_broadcast_patterns(1) / test_wsl_path(4) の解消（chat ルート方針・broadcast.html・wsl_path）
  - [ ] `CLAUDE.md`/`README.md` を動画生成プロジェクトとして書き直し、`docs/` の配信関連整理
- [ ] フェーズ2: アプリ内ワンクリック スクリプト生成（`src/lesson_generator/generator.py` + `POST /api/lessons/{id}/generate`）
- [ ] フェーズ3: ワークフロー中心UIへの再構成（画面モック相談後に着手）

## 既知の pre-existing テスト失敗（フェーズ1b/1cで解消）
- [ ] 計61件: test_api_capture(42)/test_api_stream(11)/test_wsl_path(4)/test_api_chat(3)/test_broadcast_patterns(1)
  - セッション開始前の未コミット移行作業（ルーター未登録化等）に起因。HEAD では全pass

## 授業モード
- [ ] speech-generation-flow.md を最新実装に更新とフローチャートの追加 → [plans/speech-flow-doc-update.md](plans/speech-flow-doc-update.md)
- [ ] 授業生成の授業内容とセリフのチェックと再生成を入れる

## その他
- [ ] キャラクターの色が淡いので何かおかしな設定が入っていないか調査
