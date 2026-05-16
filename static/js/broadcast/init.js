// broadcast.html 初期化

async function init() {
  if (_isRecordingMode) {
    document.body.classList.add('recording-mode');
    if (todoPanelEl) todoPanelEl.style.display = 'none';
    if (customTextContainer) customTextContainer.style.display = 'none';
  }

  // 背景画像（APIから選択済み背景を取得）
  try {
    const bgEl = document.getElementById('background');
    if (bgEl) {
      bgEl.onerror = () => {
        bgEl.style.display = 'none';
      };
    }
    const res = await fetch('/api/files/background/list');
    const data = await res.json();
    if (data.ok && data.active) {
      document.getElementById('background').src = '/resources/images/backgrounds/' + data.active;
    }
  } catch (e) {}

  // オーバーレイ設定読み込み
  try {
    const res = await fetch('/api/overlay/settings');
    const s = await res.json();
    applySettings(s);
  } catch (e) {
    console.log('設定読み込みスキップ:', e.message);
  }

  // 音量設定読み込み
  try {
    const res = await fetch('/api/broadcast/volumes');
    const v = await res.json();
    if (v.master != null) volumes.master = v.master;
    if (v.tts != null) volumes.tts = v.tts;
    if (v.bgm != null) volumes.bgm = v.bgm;
    applyVolume();
  } catch (e) {
    console.log('音量設定読み込みスキップ:', e.message);
  }

  // カスタムテキスト読み込み
  try {
    const res = await fetch('/api/overlay/custom-texts');
    const items = await res.json();
    for (const item of items) {
      addCustomTextLayer(item.id, item.label, item.content, item.layout);
    }
  } catch (e) { console.log('カスタムテキスト読み込みスキップ:', e.message); }

  // broadcast_itemsから共通プロパティをカスタムテキスト・キャプチャに適用 + 子パネル読み込み
  try {
    const allItems = await (await fetch('/api/items')).json();
    for (const bi of allItems) {
      if (bi.type === 'custom_text' && bi.id.startsWith('customtext:')) {
        const numId = parseInt(bi.id.split(':')[1]);
        const el = customTextLayers[numId];
        if (el) applyCommonStyle(el, bi);
      }
      // 子パネルの読み込み
      if (bi.children) {
        for (const child of bi.children) {
          addChildPanel(bi.id, child);
        }
      }
    }
  } catch (e) {}

  // バージョン情報取得 → カスタムテキストの変数を再展開
  try {
    const res = await fetch('/api/status');
    const st = await res.json();
    window._versionInfo = st;
    document.querySelectorAll('.custom-text-content[data-raw-content], .child-text-content[data-raw-content]').forEach(el => {
      el.textContent = replaceTextVariables(el.dataset.rawContent);
    });
  } catch (e) {}

  await loadTodo();
  // TODOはWebSocket pushで更新されるためポーリング不要
  connectWS();

  initEditMode();
}

init();
