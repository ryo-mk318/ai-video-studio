"""共有状態 - 授業再生エンジン・WebSocket接続・ブロードキャスト"""

import re

from fastapi import WebSocket

# テキストフィールドから言語タグを除去するキー
_TEXT_KEYS_TO_STRIP = {"speech", "trigger_text", "translation", "text"}
_LANG_TAG_RE = re.compile(r'\[/?lang(?::\w+)?\]|<lang\b[^>]*>|</lang>', re.IGNORECASE)


def _strip_text_fields(event: dict) -> dict:
    """イベント内のテキストフィールドから言語タグを除去する（非破壊）"""
    needs_strip = False
    for key in _TEXT_KEYS_TO_STRIP:
        val = event.get(key)
        if isinstance(val, str) and _LANG_TAG_RE.search(val):
            needs_strip = True
            break
    if not needs_strip:
        return event
    cleaned = dict(event)
    for key in _TEXT_KEYS_TO_STRIP:
        val = cleaned.get(key)
        if isinstance(val, str):
            cleaned[key] = _LANG_TAG_RE.sub('', val)
    return cleaned


# WebSocket クライアント
broadcast_clients: set[WebSocket] = set()


async def _broadcast(clients: set, event: dict):
    dead = set()
    for ws in clients:
        try:
            await ws.send_json(event)
        except Exception:
            dead.add(ws)
    clients.difference_update(dead)


async def broadcast_overlay(event: dict):
    """オーバーレイ（画面表示）にイベントを送信する（テキストフィールドの言語タグは自動除去）"""
    import logging
    _log = logging.getLogger(__name__)
    if event.get("type") == "blendshape":
        _log.info("[ws] blendshape broadcast to %d clients: %s", len(broadcast_clients), event)
    # テキスト系イベントのみタグ除去（blendshape/lipsync等はスキップ）
    cleaned = _strip_text_fields(event)
    if cleaned is not event:
        _log.info("[ws] _strip_text_fields がタグ除去: type=%s", event.get("type"))
        for key in _TEXT_KEYS_TO_STRIP:
            if event.get(key) != cleaned.get(key):
                _log.info("[ws]   %s: %s → %s", key, repr(event.get(key, "")[:100]), repr(cleaned.get(key, "")[:100]))
    # SSMLタグ残存チェック
    for key in _TEXT_KEYS_TO_STRIP:
        val = cleaned.get(key, "")
        if isinstance(val, str) and ('<lang' in val or '</lang>' in val):
            _log.warning("[ws] ⚠ broadcast後もSSMLタグ残存: %s=%s", key, repr(val[:200]))
    await _broadcast(broadcast_clients, cleaned)


async def broadcast_tts(event: dict):
    """TTS音声ソースにイベントを送信する"""
    await _broadcast(broadcast_clients, event)


async def broadcast_bgm(event: dict):
    """BGM音声イベントを broadcast.html に送信する"""
    await _broadcast(broadcast_clients, event)


async def broadcast_se(event: dict):
    """SE（効果音）イベントを broadcast.html に送信する"""
    await _broadcast(broadcast_clients, event)


async def broadcast_to_broadcast(event: dict):
    """broadcast.html専用イベントを送信する（シーン切替・音量等）"""
    await _broadcast(broadcast_clients, event)


async def _dispatch_event(event: dict):
    """イベントタイプに応じて適切なクライアントに振り分ける"""
    event_type = event.get("type", "")
    if event_type == "play_audio":
        await broadcast_tts(event)
    elif event_type in ("bgm_play", "bgm_stop", "bgm_volume"):
        await broadcast_bgm(event)
    else:
        await broadcast_overlay(event)


