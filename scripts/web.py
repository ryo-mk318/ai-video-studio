"""Web インターフェース"""

import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger(__name__)

from scripts import state
from scripts.routes.bgm import router as bgm_router
from scripts.routes.se import router as se_router
from scripts.routes.character import router as character_router
from scripts.routes.overlay import router as overlay_router
from scripts.routes.prompts import router as prompts_router
from scripts.routes.files import router as files_router
from scripts.routes.items import router as items_router
from scripts.routes.teacher import router as teacher_router
from scripts.routes.video import router as video_router
from src.ai_responder import load_character
from src import scene_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    """起動時にキャラクターをDBにシードし、動画生成に必要な設定を復元する"""
    try:
        load_character()
    except Exception:
        pass

    # 動画言語設定を復元
    try:
        from src.prompt_builder import set_stream_language
        primary = scene_config.load_config_value("stream_lang_primary")
        if primary:
            sub = scene_config.load_config_value("stream_lang_sub") or "none"
            mix = scene_config.load_config_value("stream_lang_mix") or "low"
            set_stream_language(primary, sub, mix)
            logger.info("動画言語復元: primary=%s, sub=%s, mix=%s", primary, sub, mix)
    except Exception:
        pass

    # SE自動登録
    from scripts.routes.se import scan_and_register_se
    scan_and_register_se()

    # 動画生成アプリとして起動する。配信セッションやGit/Twitch監視は自動復旧しない。

    yield

    # 終了時にリソースを解放
    logger.info("シャットダウン完了")


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SERVER_STARTED_AT = time.time()

PROJECT_DIR = Path(__file__).resolve().parent.parent

# バージョン情報
APP_VERSION = (PROJECT_DIR / "VERSION").read_text(encoding="utf-8").strip() if (PROJECT_DIR / "VERSION").exists() else "0.0.0"
try:
    import subprocess as _sp
    APP_UPDATED_AT = _sp.run(
        ["git", "log", "-1", "--format=%cI"], cwd=str(PROJECT_DIR),
        capture_output=True, text=True, timeout=5,
    ).stdout.strip() or None
except Exception:
    APP_UPDATED_AT = None
STATIC_DIR = PROJECT_DIR / "static"
STATE_FILE = PROJECT_DIR / ".server_state"
BGM_DIR = PROJECT_DIR / "resources" / "audio" / "bgm"
BGM_DIR.mkdir(parents=True, exist_ok=True)
SE_DIR = PROJECT_DIR / "resources" / "audio" / "se"
SE_DIR.mkdir(parents=True, exist_ok=True)
RESOURCES_DIR = PROJECT_DIR / "resources"
app.mount("/bgm", StaticFiles(directory=str(BGM_DIR)), name="bgm")
app.mount("/se", StaticFiles(directory=str(SE_DIR)), name="se")
app.mount("/resources", StaticFiles(directory=str(RESOURCES_DIR)), name="resources")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.middleware("http")
async def no_cache_static(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response

# ルーターを登録
app.include_router(bgm_router)
app.include_router(se_router)
app.include_router(character_router)
app.include_router(files_router)
app.include_router(items_router)
app.include_router(overlay_router)
app.include_router(prompts_router)
app.include_router(teacher_router)
app.include_router(video_router)


# --- 環境設定 ---

ENV_KEYS = [
    ("GEMINI_API_KEY", "Gemini API キー"),
    ("TTS_VOICE", "TTS 音声"),
    ("WEB_PORT", "Webサーバー ポート"),
]

MASK_KEYS = {"GEMINI_API_KEY"}


@app.get("/api/env")
async def get_env():
    result = []
    for key, label in ENV_KEYS:
        value = os.environ.get(key, "")
        if key in MASK_KEYS and value:
            value = "***"
        result.append({"key": key, "label": label, "value": value})
    return result


# --- ページ ---

@app.get("/", response_class=HTMLResponse)
async def index():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


# --- ステータス ---

@app.get("/api/status")
async def get_status():
    return {
        "version": APP_VERSION,
        "updated_at": APP_UPDATED_AT,
        "server_started_at": SERVER_STARTED_AT,
        "reader": {
            "running": state.reader.is_running,
            "queue": state.reader.queue_size,
        },
    }


if __name__ == "__main__":
    import uvicorn

    from src.scene_config import WEB_PORT
    uvicorn.run(app, host="0.0.0.0", port=WEB_PORT)
