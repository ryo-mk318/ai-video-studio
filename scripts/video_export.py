"""授業動画書き出し - Playwright録画 + WAVマージ + FFmpeg合成

Usage:
    python -m scripts.video_export --lesson-id 100 [--lang ja] [--port 8080]
"""

import array
import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import wave
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parent.parent
EXPORT_DIR = PROJECT_DIR / "exports"

STARTUP_DELAY = 5.0      # VRM読み込み完了待ち（秒）
INTER_DLG_GAP = 0.3      # dialogue間の間（秒）
SECTION_GAP = 1.2        # section間の間（秒）
END_MARGIN = 2.0         # 録画終了マージン（秒）
FPS = 30

# 進行状況（APIから参照用）
_export_status: dict[int, dict] = {}  # lesson_id → {state, progress, output, error}


def _find_ffmpeg() -> str:
    """利用可能な ffmpeg 実行ファイルを返す。"""
    candidates = [
        os.environ.get("FFMPEG_PATH"),
        shutil.which("ffmpeg"),
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    raise FileNotFoundError("ffmpeg")


# ---------------------------------------------------------------------------
# WAV ユーティリティ
# ---------------------------------------------------------------------------

def wav_duration(path: Path) -> float:
    """WAVファイルの長さを秒で返す"""
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / wf.getframerate()


def merge_wav_files(dialogue_events: list[dict], total_duration: float, output_path: Path):
    """複数のdialogue WAVを時刻オフセット付きでひとつのWAVに合成する"""
    if not dialogue_events:
        return

    # パラメータは最初のWAVから取得
    first_path = Path(dialogue_events[0]["wav_path"])
    with wave.open(str(first_path), "rb") as wf:
        framerate = wf.getframerate()
        sampwidth = wf.getsampwidth()
        nchannels = wf.getnchannels()

    total_frames = int(total_duration * framerate) + framerate  # 1秒余白
    buf = array.array("h", [0] * total_frames * nchannels)

    for evt in dialogue_events:
        start_frame = int(evt["time"] * framerate)
        with wave.open(evt["wav_path"], "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        samples = array.array("h", raw)
        for i, s in enumerate(samples):
            idx = start_frame * nchannels + i
            if idx < len(buf):
                buf[idx] = max(-32768, min(32767, buf[idx] + s))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(nchannels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(framerate)
        wf.writeframes(buf.tobytes())


# ---------------------------------------------------------------------------
# タイムライン構築
# ---------------------------------------------------------------------------

def build_timeline(lesson_id: int, lang: str, generator: str, version_number: int) -> list[dict]:
    """授業セクション → 時刻付きイベントリストに変換する"""
    from src import db
    from src.lesson_runner import _dlg_cache_path, _cache_path
    from src.lipsync import analyze_amplitude
    from src.tts_pregenerate import _parse_dialogues

    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise ValueError(f"授業が見つかりません: lesson_id={lesson_id}")

    sections = db.get_lesson_sections(
        lesson_id, lang=lang, generator=generator, version_number=version_number
    )
    if not sections:
        raise ValueError("セクションデータがありません。授業スクリプトを生成してください。")

    events: list[dict] = []
    t = STARTUP_DELAY

    # 授業開始イベント（タイトル・進捗パネル表示）
    events.append({
        "time": t,
        "type": "lesson_status",
        "state": "running",
        "lesson_name": lesson.get("name", ""),
        "sections": [
            {"title": s.get("title", ""), "section_type": s.get("section_type", "")}
            for s in sections
        ],
        "current_index": 0,
    })

    for section in sections:
        order_index = section["order_index"]
        section_type = section.get("section_type", "")
        title = section.get("title", "")
        content = section.get("content") or section.get("tts_text") or ""

        # セクション進捗更新
        events.append({
            "time": t,
            "type": "lesson_status",
            "state": "running",
            "lesson_name": lesson.get("name", ""),
            "current_index": order_index,
        })

        # セクションテキスト表示
        if content:
            events.append({
                "time": t,
                "type": "lesson_text_show",
                "text": content,
                "section_type": section_type,
            })

        dialogues = _parse_dialogues(section)
        dialogue_cache_available = False
        if dialogues:
            for dlg_index, _dlg in enumerate(dialogues):
                wav_path = _dlg_cache_path(
                    lesson_id, order_index, dlg_index, lang, generator, version_number
                )
                if wav_path.exists():
                    dialogue_cache_available = True
                    break

        if dialogues and dialogue_cache_available:
            for dlg_index, dlg in enumerate(dialogues):
                wav_path = _dlg_cache_path(
                    lesson_id, order_index, dlg_index, lang, generator, version_number
                )
                if not wav_path.exists():
                    logger.warning("WAV未生成: %s — スキップ", wav_path)
                    t += 1.0
                    continue

                duration = wav_duration(wav_path)
                lipsync_frames = analyze_amplitude(wav_path, fps=FPS)
                character = dlg.get("character", "teacher")
                avatar_id = "student" if character == "student" else "teacher"

                events.append({
                    "time": t,
                    "type": "dialogue",
                    "wav_path": str(wav_path),
                    "duration": duration,
                    "avatar_id": avatar_id,
                    "text": dlg.get("text", ""),
                    "lipsync_frames": lipsync_frames,
                })
                t += duration + INTER_DLG_GAP

        else:
            # 単話者セクション、または dialogue キャッシュ未生成時のフォールバック
            tts_text = section.get("tts_text", "")
            if tts_text:
                part_paths = _list_section_part_paths(
                    lesson_id, order_index, lang, generator, version_number
                )
                for part_index, wav_path in enumerate(part_paths):
                    duration = wav_duration(wav_path)
                    lipsync_frames = analyze_amplitude(wav_path, fps=FPS)
                    events.append({
                        "time": t,
                        "type": "dialogue",
                        "wav_path": str(wav_path),
                        "duration": duration,
                        "avatar_id": "teacher",
                        "text": tts_text,
                        "lipsync_frames": lipsync_frames,
                    })
                    t += duration + INTER_DLG_GAP

        t += SECTION_GAP

    events.append({"time": t, "type": "end"})
    return events


def _list_section_part_paths(
    lesson_id: int,
    order_index: int,
    lang: str,
    generator: str,
    version_number: int,
) -> list[Path]:
    """section_XX_part_YY.wav を欠番込みで列挙する。"""
    from src.lesson_runner import _cache_path

    sample_path = _cache_path(lesson_id, order_index, 0, lang, generator, version_number)
    base_dir = sample_path.parent
    if not base_dir.exists():
        return []

    pattern = re.compile(rf"^section_{order_index:02d}_part_(\d+)\.wav$")
    indexed_paths: list[tuple[int, Path]] = []
    for path in base_dir.glob(f"section_{order_index:02d}_part_*.wav"):
        match = pattern.match(path.name)
        if not match:
            continue
        indexed_paths.append((int(match.group(1)), path))
    indexed_paths.sort(key=lambda item: item[0])
    return [path for _, path in indexed_paths]


# ---------------------------------------------------------------------------
# WebSocket ドライバー（録画中に visual events を broadcast.html へ送信）
# ---------------------------------------------------------------------------

async def _drive_events(events: list[dict]):
    """録画と並行して broadcast.html にタイミング通りイベントを直接ブロードキャストする"""
    from scripts import state

    loop_start = asyncio.get_running_loop().time()
    logger.info("[video-export] _drive_events 開始: broadcast_clients=%d", len(state.broadcast_clients))

    for evt in events:
        wait = (loop_start + evt["time"]) - asyncio.get_event_loop().time()
        if wait > 0:
            await asyncio.sleep(wait)

        t = evt["type"]

        if t == "lesson_status":
            payload = {k: v for k, v in evt.items() if k != "time"}
            logger.info("[video-export] lesson_status 送信: state=%s clients=%d", payload.get("state"), len(state.broadcast_clients))
            await state.broadcast_overlay(payload)

        elif t == "lesson_text_show":
            await state.broadcast_overlay({
                "type": "lesson_text_show",
                "text": evt["text"],
                "section_type": evt["section_type"],
            })

        elif t == "dialogue":
            await state.broadcast_overlay({
                "type": "lipsync",
                "avatar_id": evt["avatar_id"],
                "frames": evt["lipsync_frames"],
            })
            await state.broadcast_overlay({
                "type": "comment",
                "avatar_id": evt["avatar_id"],
                "author": "ちょび" if evt["avatar_id"] == "teacher" else "生徒",
                "text": evt["text"],
            })
            await asyncio.sleep(evt["duration"])
            await state.broadcast_overlay({
                "type": "speaking_end",
                "avatar_id": evt["avatar_id"],
            })

        elif t == "end":
            await state.broadcast_overlay({"type": "lesson_status", "state": "stopped"})
            await state.broadcast_overlay({"type": "lesson_text_hide"})


async def _inject_lesson_panels(page, events: list[dict]):
    """Playwright page.evaluate でレッスンパネルを直接表示する（WS配信の補完）"""
    import json as _json

    loop_start = asyncio.get_running_loop().time()
    logger.info("[video-export] _inject_lesson_panels 開始")

    for evt in events:
        wait = (loop_start + evt["time"]) - asyncio.get_running_loop().time()
        if wait > 0:
            await asyncio.sleep(wait)

        t = evt["type"]

        try:
            if t == "lesson_status":
                state_val = evt.get("state", "")
                if state_val in ("running", "paused"):
                    lesson_name = evt.get("lesson_name", "")
                    sections = evt.get("sections")
                    kind = evt.get("kind", "lesson")
                    current_index = evt.get("current_index", 0)
                    # section_type/title → JS の showLessonProgress が期待するフィールドに変換
                    mapped = [
                        {"type": s.get("section_type", ""), "summary": s.get("title", "")}
                        for s in (sections or [])
                    ] if sections else None
                    await page.evaluate(f"""() => {{
                        if (typeof setLessonMode === 'function') setLessonMode(true);
                        if (typeof showLessonTitle === 'function')
                            showLessonTitle({_json.dumps(lesson_name)}, {_json.dumps(kind)});
                        if ({_json.dumps(mapped is not None and len(mapped) > 0)} && typeof showLessonProgress === 'function')
                            showLessonProgress({_json.dumps(mapped)}, {current_index}, {_json.dumps(kind)});
                        else if (typeof updateLessonProgress === 'function')
                            updateLessonProgress({current_index});
                    }}""")
                    logger.info("[video-export] lesson_status inject完了: name=%s sections=%d", lesson_name, len(mapped or []))
                elif state_val == "stopped":
                    await page.evaluate("() => { if (typeof setLessonMode === 'function') setLessonMode(false); }")

            elif t == "lesson_text_show":
                text = evt.get("text", "")
                section_type = evt.get("section_type", "")
                await page.evaluate(f"""() => {{
                    if (typeof showLessonText === 'function')
                        showLessonText({_json.dumps(text)}, {_json.dumps(section_type)});
                }}""")

            elif t == "dialogue":
                avatar_id = evt.get("avatar_id", "teacher")
                text = evt.get("text", "")
                frames = evt.get("lipsync_frames", [])
                duration = evt.get("duration", 3.0)
                delay = 100  # _lipsyncDelay のデフォルト
                await page.evaluate(f"""() => {{
                    const av = window.avatarInstances && window.avatarInstances[{_json.dumps(avatar_id)}];
                    if (av) {{
                        av.setLipsync({_json.dumps(frames)});
                        av.startLipsync();
                    }}
                    if (typeof showSubtitle === 'function')
                        showSubtitle({{
                            avatar_id: {_json.dumps(avatar_id)},
                            text: {_json.dumps(text)},
                            speech: {_json.dumps(text)},
                            trigger_text: '',
                            translation: '',
                            duration: {duration},
                        }});
                }}""")
                await asyncio.sleep(duration)
                await page.evaluate(f"""() => {{
                    const av = window.avatarInstances && window.avatarInstances[{_json.dumps(avatar_id)}];
                    if (av) av.stopLipsync();
                    if (typeof fadeSubtitle === 'function') fadeSubtitle({_json.dumps(avatar_id)});
                }}""")

            elif t == "end":
                await page.evaluate("() => { if (typeof setLessonMode === 'function') setLessonMode(false); }")

        except Exception as e:
            logger.warning("[video-export] inject失敗 type=%s: %s", t, e)


# ---------------------------------------------------------------------------
# Playwright 録画
# ---------------------------------------------------------------------------

async def _record_broadcast(events: list[dict], web_port: int, tmp_dir: Path) -> Path:
    """Playwright でbroadcast.htmlを録画しWebMパスを返す"""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise RuntimeError(
            "playwright がインストールされていません。\n"
            "  pip install playwright\n"
            "  playwright install chromium"
        )

    total_duration = events[-1]["time"] + END_MARGIN
    tmp_dir.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            args=[
                "--autoplay-policy=no-user-gesture-required",
                "--disable-web-security",
            ]
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(tmp_dir),
            record_video_size={"width": 1280, "height": 720},
        )
        page = await context.new_page()

        # 録画モードで開く（不要パネルを隠す）
        await page.goto(f"http://localhost:{web_port}/broadcast?recording=1")

        # VRM・WebSocket読み込み完了まで待つ（最大30秒）
        logger.info("[video-export] VRM・WS読み込み待ち...")
        try:
            await page.wait_for_function(
                "() => window.avatarInstances && window.avatarInstances['teacher']",
                timeout=30000,
            )
            logger.info("[video-export] VRM読み込み完了確認")
        except Exception as e:
            logger.warning("[video-export] VRM待ちタイムアウト（続行）: %s", e)

        # イベントドライバーを並行起動
        # _drive_events: WS経由で lipsync/comment/speaking_end を配信
        # _inject_lesson_panels: page.evaluate で直接レッスンパネルを表示（WS補完）
        ws_task = asyncio.create_task(_drive_events(events))
        inject_task = asyncio.create_task(_inject_lesson_panels(page, events))

        # 総再生時間待つ
        await asyncio.sleep(total_duration)
        await asyncio.gather(ws_task, inject_task, return_exceptions=True)

        video_webm = await page.video.path()
        await context.close()
        await browser.close()

    return Path(video_webm)


# ---------------------------------------------------------------------------
# FFmpeg 合成
# ---------------------------------------------------------------------------

def _run_ffmpeg(video_path: Path, audio_path: Path | None, output_path: Path):
    """映像 + 音声を合成して MP4 を生成する"""
    ffmpeg_bin = _find_ffmpeg()
    cmd = [ffmpeg_bin, "-y", "-i", str(video_path)]

    if audio_path and audio_path.exists():
        cmd += ["-i", str(audio_path)]
        cmd += [
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
        ]
    else:
        cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-an"]

    cmd.append(str(output_path))

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg 失敗:\n{result.stderr[-3000:]}")


# ---------------------------------------------------------------------------
# メインエントリ
# ---------------------------------------------------------------------------

async def export_lesson_video(
    lesson_id: int,
    lang: str = "ja",
    generator: str = "gemini",
    version_number: int = 1,
    web_port: int = 8080,
) -> Path:
    """授業をMP4動画に書き出す。サーバーが起動中である必要がある。"""
    EXPORT_DIR.mkdir(exist_ok=True)
    tmp_dir = EXPORT_DIR / f"tmp_{lesson_id}"

    _export_status[lesson_id] = {"state": "running", "progress": "タイムライン構築中"}

    try:
        # 1. タイムライン構築
        logger.info("[video-export] タイムライン構築: lesson_id=%d", lesson_id)
        events = await asyncio.to_thread(
            build_timeline, lesson_id, lang, generator, version_number
        )

        dialogue_events = [e for e in events if e["type"] == "dialogue"]
        total_sec = events[-1]["time"]
        logger.info("[video-export] %d dialogues, 総尺 %.1f秒", len(dialogue_events), total_sec)

        if not dialogue_events:
            raise ValueError(
                "TTS音声ファイルが見つかりません。\n"
                "管理画面でTTS事前生成を実行してから再度試してください。"
            )

        # 2. 音声マージ
        _export_status[lesson_id]["progress"] = "音声マージ中"
        merged_wav = tmp_dir / "merged_audio.wav"
        await asyncio.to_thread(merge_wav_files, dialogue_events, total_sec + END_MARGIN, merged_wav)
        logger.info("[video-export] 音声マージ完了: %s", merged_wav)

        # 3. Playwright 録画
        _export_status[lesson_id]["progress"] = f"プレビュー合成中 (推定 {total_sec:.0f}秒)"
        logger.info("[video-export] Playwright録画開始")
        video_path = await _record_broadcast(events, web_port, tmp_dir)
        logger.info("[video-export] 録画完了: %s", video_path)

        # 4. FFmpeg 合成
        _export_status[lesson_id]["progress"] = "FFmpeg合成中"
        output_path = EXPORT_DIR / f"lesson_{lesson_id}_{lang}.mp4"
        await asyncio.to_thread(_run_ffmpeg, video_path, merged_wav, output_path)
        logger.info("[video-export] MP4完成: %s", output_path)

        _export_status[lesson_id] = {
            "state": "done",
            "progress": "完了",
            "output": str(output_path),
        }
        return output_path

    except Exception as e:
        logger.error("[video-export] エラー: %s", e)
        _export_status[lesson_id] = {"state": "error", "error": str(e)}
        raise

    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# CLI エントリ
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse
    import os
    import sys

    sys.path.insert(0, str(PROJECT_DIR))

    from dotenv import load_dotenv
    load_dotenv(PROJECT_DIR / ".env")

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="授業動画書き出し")
    parser.add_argument("--lesson-id", type=int, required=True)
    parser.add_argument("--lang", default="ja")
    parser.add_argument("--generator", default="gemini")
    parser.add_argument("--version", type=int, default=1)
    parser.add_argument("--port", type=int, default=int(os.environ.get("WEB_PORT", 8080)))
    args = parser.parse_args()

    output = asyncio.run(
        export_lesson_video(
            args.lesson_id,
            lang=args.lang,
            generator=args.generator,
            version_number=args.version,
            web_port=args.port,
        )
    )
    print(f"完成: {output}")
