# TODO

## 授業動画スタジオ化リファクタリング → [plans/video-studio-refactor.md](plans/video-studio-refactor.md)
- [x] フェーズ1a: 配信コード安全削除（完了）
- [x] フェーズ1b: 配信substrateの分離リファクタ（完了）
- [x] フェーズ1c: UI・ドキュメント整理（完了）
- [ ] フェーズ2: アプリ内ワンクリック スクリプト生成（`src/lesson_generator/generator.py` + `POST /api/lessons/{id}/generate`）
- [ ] フェーズ3: ワークフロー中心UIへの再構成（画面モック相談後に着手）

## 既知のテスト失敗（Mac環境依存）
- test_wsl_path(4): WSL2専用コードのためMacでは実行不可

## 授業モード
- [ ] speech-generation-flow.md を最新実装に更新とフローチャートの追加 → [plans/speech-flow-doc-update.md](plans/speech-flow-doc-update.md)
- [ ] 授業生成の授業内容とセリフのチェックと再生成を入れる

## その他
- [ ] キャラクターの色が淡いので何かおかしな設定が入っていないか調査
