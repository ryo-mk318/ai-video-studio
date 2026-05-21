// 書き出し動画タブ — exports/ のMP4一覧

async function loadVideos() {
  const listEl = document.getElementById('videos-list');
  const countEl = document.getElementById('videos-count');
  if (!listEl) return;
  listEl.textContent = '読み込み中...';
  try {
    const resp = await fetch('/api/video/list');
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const items = await resp.json();
    if (countEl) countEl.textContent = `(${items.length}件)`;

    if (!items.length) {
      listEl.innerHTML = '<p style="color:#9a88b5;">書き出し済み動画はありません</p>';
      return;
    }

    const rows = items.map(item => {
      const name = esc(item.filename);
      const rawName = JSON.stringify(item.filename || '');
      const size = item.size_mb == null ? '-' : `${item.size_mb} MB`;
      const date = formatVideoDate(item.created_at);
      return `
        <tr>
          <td style="padding:6px 8px; font-family:monospace;">${name}</td>
          <td style="padding:6px 8px; white-space:nowrap; color:#9a88b5;">${date}</td>
          <td style="padding:6px 8px; text-align:right; white-space:nowrap;">${size}</td>
          <td style="padding:6px 8px; white-space:nowrap;">
            <button onclick='playExportedVideo(${rawName})' style="margin-right:8px; padding:4px 10px; background:#7b1fa2; color:#fff; border:none; border-radius:4px; cursor:pointer; font-size:0.76rem;">再生</button>
            <button onclick='downloadExportedVideo(${rawName})' style="margin-right:8px; padding:4px 10px; background:#00897b; color:#fff; border:none; border-radius:4px; cursor:pointer; font-size:0.76rem;">保存</button>
            <button onclick='deleteExportedVideo(${rawName})' style="padding:4px 10px; background:#c62828; color:#fff; border:none; border-radius:4px; cursor:pointer; font-size:0.76rem;">削除</button>
          </td>
        </tr>`;
    }).join('');

    listEl.innerHTML = `
      <table style="width:100%; border-collapse:collapse; font-size:0.8rem;">
        <thead>
          <tr style="border-bottom:1px solid #e0d8f0; color:#6a5590;">
            <th style="padding:6px 8px; text-align:left;">ファイル名</th>
            <th style="padding:6px 8px; text-align:left;">作成日時</th>
            <th style="padding:6px 8px; text-align:right;">サイズ</th>
            <th style="padding:6px 8px; text-align:left;">操作</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>`;
  } catch (err) {
    listEl.innerHTML = `<p style="color:#c62828;">読み込み失敗: ${esc(err.message)}</p>`;
    if (countEl) countEl.textContent = '';
  }
}

function getExportedVideoUrl(filename) {
  return `/api/video/download/${encodeURIComponent(filename)}`;
}

function getExportedVideoStreamUrl(filename) {
  return `/api/video/stream/${encodeURIComponent(filename)}`;
}

function playExportedVideo(filename) {
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  const videoId = `export-video-${Date.now()}`;
  overlay.innerHTML = `
    <div class="modal-box" style="max-width:min(960px, 92vw); width:min(960px, 92vw);">
      <h3 style="margin-bottom:10px;">${esc(filename)}</h3>
      <div class="export-video-status" style="font-size:0.82rem; color:#6a5590; margin-bottom:8px;">動画を読み込み中...</div>
      <video id="${videoId}" controls playsinline style="width:100%; max-height:70vh; background:#000; border-radius:8px;"></video>
      <div class="btn-group" style="margin-top:12px;">
        <button class="secondary" data-action="close">閉じる</button>
      </div>
    </div>`;

  let blobUrl = null;
  overlay.addEventListener('click', (e) => {
    if (e.target === overlay || e.target.dataset?.action === 'close') {
      if (blobUrl) URL.revokeObjectURL(blobUrl);
      overlay.remove();
    }
  });

  document.body.appendChild(overlay);
  const statusEl = overlay.querySelector('.export-video-status');
  const videoEl = document.getElementById(videoId);
  const setStatus = (text, isError = false) => {
    if (!statusEl) return;
    statusEl.textContent = text;
    statusEl.style.color = isError ? '#c62828' : '#6a5590';
  };

  videoEl.addEventListener('loadedmetadata', () => {
    setStatus(`読み込み完了: ${videoEl.videoWidth}x${videoEl.videoHeight} / ${videoEl.duration ? videoEl.duration.toFixed(1) : '?'}秒`);
  });
  videoEl.addEventListener('canplay', () => {
    setStatus('再生できます。左下の再生ボタンを押してください。');
  });
  videoEl.addEventListener('play', () => {
    setStatus('再生中');
  });
  videoEl.addEventListener('pause', () => {
    if (!videoEl.ended) setStatus('一時停止中');
  });
  videoEl.addEventListener('ended', () => {
    setStatus('再生完了');
  });
  videoEl.addEventListener('error', () => {
    const err = videoEl.error;
    setStatus(`動画エラー: code=${err ? err.code : 'unknown'}`, true);
  });

  fetch(getExportedVideoStreamUrl(filename))
    .then(resp => {
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      return resp.blob();
    })
    .then(blob => {
      blobUrl = URL.createObjectURL(blob);
      videoEl.src = blobUrl;
      videoEl.load();
      setStatus(`動画を読み込みました (${Math.round(blob.size / 1024)}KB)`);
    })
    .catch(err => {
      setStatus(`再生に失敗しました: ${err.message || String(err)}`, true);
    });
}

async function downloadExportedVideo(filename) {
  try {
    const resp = await fetch(getExportedVideoUrl(filename));
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const blob = await resp.blob();
    const blobUrl = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = blobUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
  } catch (err) {
    showToast('保存に失敗しました: ' + (err.message || String(err)), 'error');
  }
}

async function deleteExportedVideo(filename) {
  if (!window.confirm(`「${filename}」を削除しますか？`)) return;

  try {
    const resp = await fetch('/api/video/delete', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ filename }),
    });
    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try {
        const data = await resp.json();
        if (data?.detail) detail = data.detail;
      } catch (_) {
        // ignore parse errors and keep HTTP status message
      }
      throw new Error(detail);
    }

    if (typeof showToast === 'function') {
      showToast('書き出し動画を削除しました');
    }
    await loadVideos();
  } catch (err) {
    if (typeof showToast === 'function') {
      showToast('削除に失敗しました: ' + (err.message || String(err)), 'error');
    } else {
      alert('削除に失敗しました: ' + (err.message || String(err)));
    }
  }
}

function formatVideoDate(epochSec) {
  if (!epochSec) return '';
  const d = new Date(epochSec * 1000);
  if (isNaN(d.getTime())) return '';
  const pad = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}/${pad(d.getMonth() + 1)}/${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
