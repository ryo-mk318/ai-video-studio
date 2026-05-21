"""動画書き出しルート"""

import asyncio
import logging
import os
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter()

EXPORT_DIR = Path(__file__).resolve().parent.parent.parent / "exports"


class ExportRequest(BaseModel):
    lang: str = "ja"
    generator: str = "gemini"
    version_number: int = 1


class DeleteVideoRequest(BaseModel):
    filename: str


@router.post("/api/video/export/{lesson_id}")
async def start_export(lesson_id: int, body: ExportRequest, background_tasks: BackgroundTasks, request: Request):
    """授業の動画書き出しをバックグラウンドで開始する"""
    from scripts.video_export import _export_status, export_lesson_video

    if _export_status.get(lesson_id, {}).get("state") == "running":
        raise HTTPException(status_code=409, detail="すでに書き出し中です")

    web_port = request.url.port or int(os.environ.get("WEB_PORT", 8080))

    async def _run():
        try:
            await export_lesson_video(
                lesson_id,
                lang=body.lang,
                generator=body.generator,
                version_number=body.version_number,
                web_port=web_port,
            )
        except Exception:
            pass  # エラーは _export_status に記録済み

    background_tasks.add_task(_run)
    return {"message": "書き出し開始", "lesson_id": lesson_id}


@router.get("/api/video/export/{lesson_id}/status")
async def export_status(lesson_id: int):
    """書き出しの進行状況を返す"""
    from scripts.video_export import _export_status

    status = _export_status.get(lesson_id)
    if not status:
        return {"state": "idle"}
    return status


@router.get("/api/video/list")
async def list_videos():
    """書き出し済みMP4の一覧を返す"""
    EXPORT_DIR.mkdir(exist_ok=True)
    files = sorted(EXPORT_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "filename": f.name,
            "size_mb": round(f.stat().st_size / 1024 / 1024, 1),
            "created_at": f.stat().st_mtime,
            "url": f"/api/video/download/{f.name}",
        }
        for f in files
    ]


@router.get("/api/video/download/{filename}")
async def download_video(filename: str):
    """書き出し済みMP4をダウンロードする"""
    path = EXPORT_DIR / filename
    if not path.exists() or not path.name.endswith(".mp4"):
        raise HTTPException(status_code=404, detail="ファイルが見つかりません")
    return FileResponse(str(path), media_type="video/mp4", filename=filename)


@router.get("/api/video/stream/{filename}")
async def stream_video(filename: str):
    """書き出し済みMP4をインライン再生用に返す"""
    path = EXPORT_DIR / filename
    if not path.exists() or not path.name.endswith(".mp4"):
        raise HTTPException(status_code=404, detail="ファイルが見つかりません")
    return FileResponse(str(path), media_type="video/mp4")


@router.delete("/api/video/{filename}")
async def delete_video(filename: str):
    """書き出し済みMP4を削除する"""
    path = (EXPORT_DIR / filename).resolve()
    export_dir = EXPORT_DIR.resolve()
    if export_dir not in path.parents or path.suffix.lower() != ".mp4":
        raise HTTPException(status_code=400, detail="削除できないファイルです")
    if not path.exists():
        raise HTTPException(status_code=404, detail="ファイルが見つかりません")
    path.unlink()
    return {"ok": True, "filename": filename}


@router.post("/api/video/delete")
async def delete_video_post(body: DeleteVideoRequest):
    """書き出し済みMP4をPOST経由で削除する"""
    filename = body.filename or ""
    path = (EXPORT_DIR / filename).resolve()
    export_dir = EXPORT_DIR.resolve()
    if export_dir not in path.parents or path.suffix.lower() != ".mp4":
        raise HTTPException(status_code=400, detail="削除できないファイルです")
    if not path.exists():
        raise HTTPException(status_code=404, detail="ファイルが見つかりません")
    path.unlink()
    return {"ok": True, "filename": filename}
