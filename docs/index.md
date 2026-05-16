# AI Video Studio

AIキャラクターのセリフ生成、TTS音声生成、字幕・アバター付きプレビュー、MP4書き出しを行うローカル動画生成アプリ。

## 主な機能

- **キャラクター設定** - 名前、プロンプト、ルール、感情、TTS voice/style、VRMをGUIで管理
- **動画コンテンツ管理** - 授業動画・紹介動画のカテゴリ、セクション、台本、バージョンを管理
- **TTS一括生成** - セクションごとの音声を事前生成してキャッシュ
- **動画プレビュー** - `/broadcast` で字幕、教材テキスト、VRMアバター、口パクを確認
- **MP4書き出し** - GUIの「MP4書き出し」から `exports/` に動画を生成
- **画面デザイン** - 背景、アバター、字幕、教材パネル、カスタムテキストの配置を調整
- **音素材管理** - BGM、SE、読み上げ音量を管理

## ドキュメント

### アバター

- [アバター表示・アニメーション調査](avatar-research.md)
- [3Dモデル調査](3d-model-research.md)
- [VRM変換 作業ログ](vrm-conversion-log.md)

### 音声・発話

- [発話生成フロー](speech-generation-flow.md)
- [ボイスサンプル比較](voice-samples.md)

### 運用・設計

- [リソース管理](resource-management.md)
- [バージョニング規則](versioning.md)
