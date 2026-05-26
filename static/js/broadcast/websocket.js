// WebSocket接続（統合: overlay + tts + bgm）

// avatar_id に基づきアバターインスタンスを取得
function getAvatar(avatarId) {
  return window.avatarInstances?.[avatarId];
}

function playPreviewAudio(data) {
  try {
    if (!data?.data) return;
    if (_previewAudio) {
      _previewAudio.pause();
      _previewAudio = null;
    }
    if (_previewAudioUrl) {
      URL.revokeObjectURL(_previewAudioUrl);
      _previewAudioUrl = null;
    }
    const mime = data.mime || 'audio/wav';
    const bytes = Uint8Array.from(atob(data.data), c => c.charCodeAt(0));
    const blob = new Blob([bytes], { type: mime });
    _previewAudioUrl = URL.createObjectURL(blob);
    const audio = new Audio(_previewAudioUrl);
    audio.volume = data.volume != null ? data.volume : Math.min(1, (volumes.master || 1) * (volumes.tts || 1));
    _previewAudio = audio;
    audio.onended = () => {
      if (_previewAudioUrl) {
        URL.revokeObjectURL(_previewAudioUrl);
        _previewAudioUrl = null;
      }
      _previewAudio = null;
    };
    audio.play().catch(err => console.warn('[preview-audio] play failed:', err));
  } catch (err) {
    console.warn('[preview-audio] decode failed:', err);
  }
}

function connectWS() {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
  const ws = new WebSocket(`${protocol}//${location.host}/ws/broadcast`);
  window._ws = ws;  // グローバル参照（C# JS注入からの音量保存用）

  ws.onmessage = (e) => {
    const data = JSON.parse(e.data);

    switch (data.type) {
      // オーバーレイイベント
      case 'comment':
        _pendingSubtitle = data;
        // 字幕はlipsyncイベント受信時に表示（タイミング同期）
        // lipsyncが来ない場合のフォールバック（2秒で強制表示）
        clearTimeout(_pendingSubtitleFallback);
        _pendingSubtitleFallback = setTimeout(() => {
          if (_pendingSubtitle) { showSubtitle(_pendingSubtitle); _pendingSubtitle = null; }
        }, 2000);
        // C#パネルにコメント転送
        if (window.chrome?.webview) {
          window.chrome.webview.postMessage({ _comment: data });
        }
        break;
      case 'speaking_end':
        fadeSubtitle(data.avatar_id || _pendingSubtitle?.avatar_id);
        break;
      case 'settings_update':
        if (!_saving) {
          applySettings(data);
          // customtext/captureアイテムの共通プロパティ適用
          for (const [key, val] of Object.entries(data)) {
            if (typeof val !== 'object' || key === 'type') continue;
            if (key.startsWith('customtext:')) {
              const id = parseInt(key.split(':')[1]);
              const el = customTextLayers[id];
              if (el) {
                applyCommonStyle(el, val);
                if (val.content != null) {
                  const ct = el.querySelector('.custom-text-content');
                  if (ct) { ct.dataset.rawContent = val.content; ct.textContent = replaceTextVariables(val.content); }
                }
              }
            } else if (key.startsWith('capture:')) {
              const id = key.split(':')[1];
              const el = captureLayers[id];
              if (el) applyCommonStyle(el, val);
            } else if (key.startsWith('child:')) {
              const el = childPanelEls[key];
              if (el) applyCommonStyle(el, val);
            }
          }
        }
        break;

      // サーバー再起動 → ページリロード（HTML/JS更新を反映）
      case 'server_restart':
        console.log('[WS] server_restart received, reloading...');
        setTimeout(() => location.reload(), 500);
        return;

      // C#未接続時のみ、ブラウザで音声フォールバック再生する
      case 'play_audio':
        playPreviewAudio(data);
        break;

      // 音量制御（C#アプリに転送）
      case 'volume':
        if (data.source && data.volume != null) {
          volumes[data.source] = data.volume;
          applyVolume();
        }
        break;


      // VRMアバター制御（avatar_id でルーティング）
      case 'blendshape': {
        const avatar = getAvatar(data.avatar_id);
        if (avatar && data.shapes) avatar.setBlendShapes(data.shapes);
        if (avatar && data.gesture) avatar.playGesture(data.gesture);
        break;
      }
      case 'lipsync': {
        clearTimeout(_pendingSubtitleFallback);
        const avatar = getAvatar(data.avatar_id);
        if (avatar && data.frames) {
          const delay = _lipsyncDelay;
          avatar.setLipsync(data.frames);
          clearTimeout(_syncTimer);
          const doStart = () => {
            if (_pendingSubtitle) { showSubtitle(_pendingSubtitle); _pendingSubtitle = null; }
            avatar.startLipsync();
          };
          if (delay > 0) {
            _syncTimer = setTimeout(doStart, delay);
          } else {
            doStart();
          }
          console.log(`[Sync] lipsync: avatar=${data.avatar_id}, ${data.frames.length} frames, delay=${delay}ms`);
        }
        break;
      }
      case 'lipsync_stop': {
        const avatar = getAvatar(data.avatar_id);
        if (avatar) avatar.stopLipsync();
        break;
      }

      // 生徒アバター表示/非表示
      case 'student_avatar_show': {
        const area = document.getElementById('avatar-area-2');
        if (area) area.style.display = 'block';
        const student = window.avatarInstances?.['student'];
        if (student && data.vrm) {
          student.loadVRM(`/resources/vrm/${data.vrm}`);
        }
        break;
      }
      case 'student_avatar_hide': {
        const area = document.getElementById('avatar-area-2');
        if (area) area.style.display = 'none';
        break;
      }

      // TODO更新（WebSocket push）
      case 'todo_update':
        renderTodoItems(data.items || []);
        break;

      // カスタムテキスト
      case 'custom_text_add':
        addCustomTextLayer(data.id, data.label, data.content, data.layout);
        break;
      case 'custom_text_update':
        updateCustomTextLayer(data.id, data);
        break;
      case 'custom_text_remove':
        removeCustomTextLayer(data.id);
        break;

      // 子パネル
      case 'child_panel_add':
        addChildPanel(data.parentId, data);
        break;
      case 'child_panel_remove':
        removeChildPanel(data.id);
        break;

      // 授業テキスト
      case 'lesson_text_show':
        // display_properties はJS側で無視（自動算出に統一）。section_type のみ参照
        showLessonText(data.text, data.section_type);
        break;
      case 'lesson_text_hide':
        hideLessonText();
        break;

      // 授業ステータス（パネル表示切替 + タイトル + 進捗パネル更新）
      case 'lesson_status':
        console.log('[WS] lesson_status received: state=' + data.state + ' name=' + data.lesson_name + ' sections=' + (data.sections ? data.sections.length : 'none'));
        if (data.state === 'running' || data.state === 'paused') {
          const kind = data.kind || 'lesson';
          setLessonMode(true);
          if (data.lesson_name) {
            showLessonTitle(data.lesson_name, kind);
          } else {
            // C#（軽量更新）からのイベント: 既存タイトルが残っていれば再表示
            reshowLessonTitleIfHasContent();
          }
          if (data.sections) {
            console.log('[WS] showLessonProgress: ' + data.sections.length + ' sections');
            showLessonProgress(data.sections, data.current_index, kind);
          } else {
            updateLessonProgress(data.current_index);
          }
        } else {
          setLessonMode(false);
        }
        break;

      // 素材変更
      case 'avatar_vrm_change':
        if (data.url) loadVRM(data.url);
        break;
      case 'avatar2_vrm_change':
        if (data.url && window.avatarInstances?.['student']) {
          window.avatarInstances['student'].loadVRM(data.url);
        }
        break;
      case 'background_change':
        if (data.url) document.getElementById('background').src = data.url;
        break;
    }
  };

  ws.onclose = () => { window._ws = null; setTimeout(connectWS, 3000); };
  ws.onerror = () => ws.close();
}
