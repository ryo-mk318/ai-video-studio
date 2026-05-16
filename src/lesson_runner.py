"""授業TTSキャッシュユーティリティ — パス解決・キャッシュ管理"""

import logging
import shutil
from enum import Enum
from pathlib import Path

from src import db

PROJECT_DIR = Path(__file__).resolve().parent.parent
LESSON_AUDIO_DIR = PROJECT_DIR / "resources" / "audio" / "lessons"

logger = logging.getLogger(__name__)


class LessonState(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"


def _cache_path(lesson_id: int, order_index: int, part_index: int, lang: str = "ja", generator: str = "gemini", version_number: int = 1) -> Path:
    """TTSキャッシュファイルのパスを返す（バージョン別サブディレクトリ、旧パス互換あり）

    パス解決順序:
    1. 新パス: {lesson_id}/{lang}/{generator}/v{N}/section_*.wav
    2. バージョニング前互換: {lesson_id}/{lang}/{generator}/section_*.wav（v1のみ）
    3. generator導入前互換: {lesson_id}/{lang}/section_*.wav（v1+geminiのみ）
    """
    filename = f"section_{order_index:02d}_part_{part_index:02d}.wav"
    new_path = LESSON_AUDIO_DIR / str(lesson_id) / lang / generator / f"v{version_number}" / filename
    if new_path.exists():
        return new_path
    # 旧パス互換（バージョニング導入前: generator直下、v1のみ）
    if version_number == 1:
        pre_ver = LESSON_AUDIO_DIR / str(lesson_id) / lang / generator / filename
        if pre_ver.exists():
            return pre_ver
        # generator導入前互換（lang直下、geminiのみ）
        if generator == "gemini":
            legacy = LESSON_AUDIO_DIR / str(lesson_id) / lang / filename
            if legacy.exists():
                return legacy
    return new_path


def _dlg_cache_path(lesson_id: int, order_index: int, dlg_index: int, lang: str = "ja", generator: str = "gemini", version_number: int = 1) -> Path:
    """dialogue用TTSキャッシュファイルのパスを返す（バージョン別サブディレクトリ、旧パス互換あり）"""
    filename = f"section_{order_index:02d}_dlg_{dlg_index:02d}.wav"
    new_path = LESSON_AUDIO_DIR / str(lesson_id) / lang / generator / f"v{version_number}" / filename
    if new_path.exists():
        return new_path
    if version_number == 1:
        pre_ver = LESSON_AUDIO_DIR / str(lesson_id) / lang / generator / filename
        if pre_ver.exists():
            return pre_ver
        if generator == "gemini":
            legacy = LESSON_AUDIO_DIR / str(lesson_id) / lang / filename
            if legacy.exists():
                return legacy
    return new_path


def clear_dialogue_tts_cache(lesson_id: int, order_index: int, dlg_index: int,
                             lang: str = "ja", generator: str = "gemini",
                             version_number: int = 1) -> int:
    """dialogue 単位のTTSキャッシュ（section_XX_dlg_YY.wav）を削除する。

    新パス＋旧パス互換すべての該当ファイルを削除する。
    返り値: 削除したファイル数
    """
    filename = f"section_{order_index:02d}_dlg_{dlg_index:02d}.wav"
    candidates: list[Path] = [
        LESSON_AUDIO_DIR / str(lesson_id) / lang / generator / f"v{version_number}" / filename,
    ]
    if version_number == 1:
        candidates.append(LESSON_AUDIO_DIR / str(lesson_id) / lang / generator / filename)
        if generator == "gemini":
            candidates.append(LESSON_AUDIO_DIR / str(lesson_id) / lang / filename)
    deleted = 0
    for p in candidates:
        if p.exists():
            p.unlink(missing_ok=True)
            deleted += 1
    return deleted


def clear_tts_cache(lesson_id: int, order_index: int | None = None, lang: str | None = None,
                    generator: str | None = None, version_number: int | None = None):
    """TTSキャッシュを削除する

    Args:
        lesson_id: レッスンID
        order_index: 指定時はそのセクションのみ、Noneなら全セクション
        lang: 指定時はその言語のみ、Noneなら全言語
        generator: 指定時はそのジェネレータのキャッシュのみ、Noneなら全ジェネレータ
        version_number: 指定時はそのバージョンのみ、Noneなら全バージョン
    """

    def _delete_files_in_dir(d: Path, oi: int | None):
        """ディレクトリ内のセクションファイルを削除"""
        if not d.exists():
            return
        if oi is not None:
            for f in d.glob(f"section_{oi:02d}_*.wav"):
                f.unlink(missing_ok=True)
        else:
            shutil.rmtree(d, ignore_errors=True)

    def _clear_gen_dir(gen_dir: Path, oi: int | None, vn: int | None):
        """generator ディレクトリ配下のキャッシュ削除"""
        if not gen_dir.exists():
            return
        if vn is not None:
            # 特定バージョンのみ
            _delete_files_in_dir(gen_dir / f"v{vn}", oi)
            # v1 の場合はgenerator直下のレガシーファイルも削除
            if vn == 1:
                _delete_files_in_dir(gen_dir, oi) if oi is not None else None
                if oi is not None:
                    for f in gen_dir.glob(f"section_{oi:02d}_*.wav"):
                        f.unlink(missing_ok=True)
                else:
                    # generator直下のwavファイルのみ削除（v*サブディレクトリは残す）
                    for f in gen_dir.glob("section_*.wav"):
                        f.unlink(missing_ok=True)
        else:
            # 全バージョン（generator配下ごと削除）
            if oi is not None:
                # generator直下のファイル
                for f in gen_dir.glob(f"section_{oi:02d}_*.wav"):
                    f.unlink(missing_ok=True)
                # v*サブディレクトリ内のファイル
                for sub in gen_dir.iterdir():
                    if sub.is_dir() and sub.name.startswith("v"):
                        for f in sub.glob(f"section_{oi:02d}_*.wav"):
                            f.unlink(missing_ok=True)
            else:
                shutil.rmtree(gen_dir, ignore_errors=True)

    if generator is not None:
        # 特定generatorのキャッシュのみ削除
        if lang:
            gen_dir = LESSON_AUDIO_DIR / str(lesson_id) / lang / generator
            _clear_gen_dir(gen_dir, order_index, version_number)
            # v1+gemini: lang直下のレガシーファイルも削除
            if version_number in (None, 1) and generator == "gemini":
                lang_dir = LESSON_AUDIO_DIR / str(lesson_id) / lang
                if lang_dir.exists() and order_index is not None:
                    for f in lang_dir.glob(f"section_{order_index:02d}_*.wav"):
                        f.unlink(missing_ok=True)
                elif lang_dir.exists():
                    for f in lang_dir.glob("section_*.wav"):
                        f.unlink(missing_ok=True)
        else:
            lesson_dir = LESSON_AUDIO_DIR / str(lesson_id)
            if not lesson_dir.exists():
                return
            for lang_dir in lesson_dir.iterdir():
                if lang_dir.is_dir():
                    gen_dir = lang_dir / generator
                    _clear_gen_dir(gen_dir, order_index, version_number)
        return

    # generator=None → 全ジェネレータ削除
    if version_number is not None:
        # 特定バージョンだけ削除（全generator内のv{N}を削除）
        if lang:
            lang_dir = LESSON_AUDIO_DIR / str(lesson_id) / lang
        else:
            lang_dir = LESSON_AUDIO_DIR / str(lesson_id)
        if not lang_dir.exists():
            return
        if lang:
            # lang直下のレガシーファイル（v1のみ）
            if version_number == 1 and order_index is not None:
                for f in lang_dir.glob(f"section_{order_index:02d}_part_*.wav"):
                    f.unlink(missing_ok=True)
            elif version_number == 1:
                for f in lang_dir.glob("section_*_part_*.wav"):
                    f.unlink(missing_ok=True)
            # 各generator内のv{N}
            for sub in lang_dir.iterdir():
                if sub.is_dir() and not sub.name.startswith("v"):
                    _clear_gen_dir(sub, order_index, version_number)
        else:
            for ld in lang_dir.iterdir():
                if ld.is_dir():
                    if version_number == 1 and order_index is not None:
                        for f in ld.glob(f"section_{order_index:02d}_part_*.wav"):
                            f.unlink(missing_ok=True)
                    for sub in ld.iterdir():
                        if sub.is_dir() and not sub.name.startswith("v"):
                            _clear_gen_dir(sub, order_index, version_number)
        return

    # version_number=None, generator=None → 既存動作（全削除）
    if lang:
        lesson_dir = LESSON_AUDIO_DIR / str(lesson_id) / lang
    else:
        lesson_dir = LESSON_AUDIO_DIR / str(lesson_id)
    if not lesson_dir.exists():
        return
    if order_index is not None:
        # レガシーファイル（lang直下）
        for f in lesson_dir.glob(f"section_{order_index:02d}_part_*.wav"):
            f.unlink(missing_ok=True)
        # generatorサブディレクトリ内のファイル
        if lang:
            for sub in lesson_dir.iterdir():
                if sub.is_dir():
                    _clear_gen_dir(sub, order_index, None)
    else:
        shutil.rmtree(lesson_dir, ignore_errors=True)


def get_tts_cache_info(lesson_id: int, lang: str = "ja", generator: str = "gemini",
                       version_number: int = 1) -> list[dict]:
    """TTSキャッシュの状況を返す（part形式 + dlg形式の両方を検索）

    Args:
        lesson_id: レッスンID
        lang: 言語
        generator: ジェネレータ
        version_number: バージョン番号
    """
    sections_map: dict[int, list[dict]] = {}
    seen: set[tuple[int, str, int]] = set()  # (order_index, type, index) 重複排除

    # スキャン対象ディレクトリ（優先順: 新パス → バージョニング前 → generator導入前）
    scan_dirs: list[Path] = []
    ver_dir = LESSON_AUDIO_DIR / str(lesson_id) / lang / generator / f"v{version_number}"
    if ver_dir.exists():
        scan_dirs.append(ver_dir)
    if version_number == 1:
        gen_dir = LESSON_AUDIO_DIR / str(lesson_id) / lang / generator
        if gen_dir.exists():
            scan_dirs.append(gen_dir)
        if generator == "gemini":
            legacy_dir = LESSON_AUDIO_DIR / str(lesson_id) / lang
            if legacy_dir.exists():
                scan_dirs.append(legacy_dir)

    for scan_dir in scan_dirs:
        # part形式: section_00_part_00.wav
        for f in sorted(scan_dir.glob("section_*_part_*.wav")):
            parts = f.stem.split("_")  # section_00_part_00
            oi = int(parts[1])
            pi = int(parts[3])
            key = (oi, "part", pi)
            if key not in seen:
                seen.add(key)
                st = f.stat()
                sections_map.setdefault(oi, []).append({
                    "part_index": pi,
                    "path": str(f.relative_to(PROJECT_DIR)),
                    "size": st.st_size,
                    # ブラウザキャッシュバスター用（再生成検知）。整数化して URL に乗せやすくする
                    "mtime": int(st.st_mtime),
                })
        # dlg形式: section_00_dlg_00.wav
        for f in sorted(scan_dir.glob("section_*_dlg_*.wav")):
            parts = f.stem.split("_")  # section_00_dlg_00
            oi = int(parts[1])
            di = int(parts[3])
            key = (oi, "dlg", di)
            if key not in seen:
                seen.add(key)
                st = f.stat()
                sections_map.setdefault(oi, []).append({
                    "part_index": di,
                    "path": str(f.relative_to(PROJECT_DIR)),
                    "size": st.st_size,
                    "mtime": int(st.st_mtime),
                })

    # DB上のセクション数に合わせて返す
    db_sections = db.get_lesson_sections(lesson_id, lang=lang, generator=generator,
                                          version_number=version_number)
    result = []
    for i, sec in enumerate(db_sections):
        result.append({
            "order_index": sec["order_index"],
            "section_id": sec["id"],
            "parts": sections_map.get(sec["order_index"], []),
        })
    return result


