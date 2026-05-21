# AI Video Studio

AIキャラクターのセリフ生成、TTS音声生成、字幕・アバター付きプレビュー、MP4書き出しを行うローカル動画生成アプリ。

## 主な機能

- **キャラクター設定** - 名前、プロンプト、ルール、感情、TTS voice/style、VRMをGUIで管理
- **動画コンテンツ管理** - 授業動画・紹介動画のカテゴリ、セクション、台本、バージョンを管理
- **TTS一括生成** - セクションごとの音声を事前生成してキャッシュ
- **動画プレビュー** - `/broadcast` で字幕、教材テキスト、アバター、口パクを確認
- **MP4書き出し** - GUIの「動画書き出し」から `exports/` に動画を生成
- **画面デザイン** - 背景、アバター、字幕、教材パネル、カスタムテキストの配置を調整
- **音素材管理** - BGM、SE、読み上げ音量を管理

## セットアップ

### 前提条件

- Python 3.10以上
- FFmpeg

### インストール

```bash
pip install -r requirements.txt
```

### 環境変数

```bash
cp .env.example .env
```

`.env` に最低限以下を設定します。

```env
WEB_PORT=8080
GEMINI_API_KEY=your_api_key_here
TTS_VOICE=Aoede
```

## 起動

```bash
./server.sh
```

ブラウザで [http://127.0.0.1:8080](http://127.0.0.1:8080) を開きます。

## 基本ワークフロー

1. `キャラクター` でキャラ、声、VRM、ライティングを設定
2. `動画コンテンツ` で授業動画または紹介動画を作成
3. セクション台本を生成またはインポート
4. `TTS一括生成` で音声を作成
5. `動画プレビュー` で見た目と口パクを確認
6. `MP4書き出し` で動画を生成
7. `書き出し動画` タブで再生・保存

## 保存先

- 書き出し動画: `exports/*.mp4`
- TTSキャッシュ: `data/audio_cache/`
- 背景画像: `resources/images/backgrounds/`
- VRMモデル: `resources/vrm/`
- BGM: `resources/audio/bgm/`
- SE: `resources/audio/se/`
