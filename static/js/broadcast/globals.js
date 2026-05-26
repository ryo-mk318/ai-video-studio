// broadcast.html 共有グローバル変数・DOM参照
// console.log キャプチャは /static/js/lib/console-forwarder.js が担当
const _qs = new URLSearchParams(location.search);
const _isRecordingMode = _qs.get('recording') === '1';

// === DOM参照 ===
const subtitleEl = document.getElementById('subtitle');
const subtitle2El = document.getElementById('subtitle-2');
const todoPanelEl = document.getElementById('todo-panel');
const todoListEl = document.getElementById('todo-list');
let fadeTimerTeacher = null;
let fadeTimerStudent = null;
let todoSettings = {};

// === 音量管理（C#アプリ + ブラウザフォールバック再生） ===
let volumes = { master: 0.8, tts: 0.8, bgm: 1.0, se: 0.8 };
let _previewAudio = null;
let _previewAudioUrl = null;

// === リップシンク同期 ===
let _lipsyncDelay = 0;
let _syncTimer = null;
let _pendingSubtitle = null;
let _pendingSubtitleFallback = null;  // lipsyncが来ない場合の強制表示タイマー

function applyVolume() {
  // WebView2パネルに音量+syncDelay同期通知
  try { window.chrome?.webview?.postMessage({_volumeSync: {...volumes, lipsyncDelay: _lipsyncDelay}}); } catch(e){}
}

// === アイテムレジストリ（editSaveで共通ループに使用） ===
const ITEM_REGISTRY = [
  { id: 'avatar-area-1', prefix: 'avatar1', hasSize: true, defaultZ: 5 },
  { id: 'avatar-area-2', prefix: 'avatar2', hasSize: true, defaultZ: 4 },
  { id: 'subtitle', prefix: 'subtitle', hasSize: false, defaultZ: 20 },
  { id: 'subtitle-2', prefix: 'subtitle2', hasSize: false, defaultZ: 20 },
  { id: 'todo-panel', prefix: 'todo', hasSize: true, defaultZ: 20 },
  { id: 'lesson-title-panel', prefix: 'lesson_title', hasSize: true, defaultZ: 12, skipVisible: true },
  { id: 'lesson-text-panel', prefix: 'lesson_text', hasSize: true, defaultZ: 12, skipVisible: true },
  { id: 'lesson-progress-panel', prefix: 'lesson_progress', hasSize: true, defaultZ: 12, skipVisible: true },
];

// === カスタムテキスト ===
const customTextContainer = document.getElementById('custom-text-container');
const customTextLayers = {};

// === 子パネル ===
const childPanelEls = {};  // id → DOM要素

// === キャプチャレイヤー ===
const captureLayers = {};  // id → DOM要素（使用時に追加）

// === フローティング設定パネル状態 ===
const _spPanel = document.getElementById('settings-panel');
const _spTitle = document.getElementById('sp-title');
const _spBody = document.getElementById('sp-body');
const _schemaCache = {};  // item_type → schema
let _spItemId = null;     // 現在開いているアイテムID
let _spSaveTimer = null;

// === 編集モード状態 ===
const isEmbedded = new URLSearchParams(location.search).has('embedded') || window.parent !== window;
if (isEmbedded) document.body.classList.add('embedded');
let _saveTimer = null;
let _saving = false;  // editSave中はsettings_updateを無視
let _selectedEditable = null;
