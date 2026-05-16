"""lesson_runner モジュールレベルユーティリティのテスト（TTSキャッシュ・パス解決）"""

import struct
import wave
from pathlib import Path

import pytest

from src.lesson_runner import (
    LESSON_AUDIO_DIR,
    LessonState,
    _cache_path,
    _dlg_cache_path,
    clear_tts_cache,
    get_tts_cache_info,
)


def _create_test_wav(path: Path, duration: float = 1.0, sample_rate: int = 24000):
    path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = int(sample_rate * duration)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{n_frames}h", *([1000] * n_frames)))


class TestLessonState:
    def test_enum_values(self):
        assert LessonState.IDLE == "idle"
        assert LessonState.RUNNING == "running"
        assert LessonState.PAUSED == "paused"


class TestTtsCache:
    """TTSキャッシュ関連のテスト"""

    def test_cache_path(self):
        p = _cache_path(1, 0, 2)
        assert p.name == "section_00_part_02.wav"
        assert "lessons/1/ja/gemini/v1/" in str(p)

    def test_cache_path_with_generator(self):
        p = _cache_path(1, 0, 2, generator="claude")
        assert "lessons/1/ja/claude/v1/" in str(p)
        assert p.name == "section_00_part_02.wav"

    def test_cache_path_with_version(self):
        p = _cache_path(1, 0, 2, version_number=3)
        assert "lessons/1/ja/gemini/v3/" in str(p)
        assert p.name == "section_00_part_02.wav"

    def test_cache_path_v2_no_legacy_fallback(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        gen_dir = tmp_path / "1" / "ja" / "gemini"
        gen_dir.mkdir(parents=True)
        (gen_dir / "section_00_part_00.wav").write_bytes(b"legacy")

        p = _cache_path(1, 0, 0, generator="gemini", version_number=2)
        assert "v2" in str(p)
        assert not p.exists()

    def test_cache_path_legacy_fallback(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        legacy_dir = tmp_path / "1" / "ja"
        legacy_dir.mkdir(parents=True)
        legacy_file = legacy_dir / "section_00_part_00.wav"
        legacy_file.write_bytes(b"legacy")

        p = _cache_path(1, 0, 0, generator="gemini")
        assert p == legacy_file

    def test_cache_path_no_legacy_for_claude(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        legacy_dir = tmp_path / "1" / "ja"
        legacy_dir.mkdir(parents=True)
        (legacy_dir / "section_00_part_00.wav").write_bytes(b"legacy")

        p = _cache_path(1, 0, 0, generator="claude")
        assert "claude" in str(p)
        assert not p.exists()

    def test_cache_path_pre_versioning_fallback(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        gen_dir = tmp_path / "1" / "ja" / "gemini"
        gen_dir.mkdir(parents=True)
        pre_ver_file = gen_dir / "section_00_part_00.wav"
        pre_ver_file.write_bytes(b"pre-versioning")

        p = _cache_path(1, 0, 0, generator="gemini", version_number=1)
        assert p == pre_ver_file

    def test_cache_path_new_path_preferred(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        legacy_dir = tmp_path / "1" / "ja"
        legacy_dir.mkdir(parents=True)
        (legacy_dir / "section_00_part_00.wav").write_bytes(b"legacy")
        gen_dir = tmp_path / "1" / "ja" / "gemini"
        gen_dir.mkdir(parents=True)
        (gen_dir / "section_00_part_00.wav").write_bytes(b"pre-ver")
        new_dir = gen_dir / "v1"
        new_dir.mkdir(parents=True)
        new_file = new_dir / "section_00_part_00.wav"
        new_file.write_bytes(b"new")

        p = _cache_path(1, 0, 0, generator="gemini")
        assert p == new_file

    def test_dlg_cache_path(self):
        p = _dlg_cache_path(1, 3, 1, lang="en")
        assert p.name == "section_03_dlg_01.wav"
        assert "lessons/1/en/gemini/v1/" in str(p)

    def test_dlg_cache_path_with_version(self):
        p = _dlg_cache_path(1, 3, 1, lang="en", version_number=2)
        assert "lessons/1/en/gemini/v2/" in str(p)

    def test_dlg_cache_path_legacy_fallback(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        legacy_dir = tmp_path / "1" / "ja"
        legacy_dir.mkdir(parents=True)
        legacy_file = legacy_dir / "section_00_dlg_00.wav"
        legacy_file.write_bytes(b"legacy")

        p = _dlg_cache_path(1, 0, 0, generator="gemini")
        assert p == legacy_file

    def test_clear_tts_cache_all(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        lesson_dir = tmp_path / "42"
        lesson_dir.mkdir()
        (lesson_dir / "section_00_part_00.wav").write_bytes(b"x")
        (lesson_dir / "section_01_part_00.wav").write_bytes(b"x")

        clear_tts_cache(42)
        assert not lesson_dir.exists()

    def test_clear_tts_cache_section(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        lesson_dir = tmp_path / "1"
        lesson_dir.mkdir()
        (lesson_dir / "section_00_part_00.wav").write_bytes(b"x")
        (lesson_dir / "section_01_part_00.wav").write_bytes(b"x")

        clear_tts_cache(1, order_index=0)
        assert not (lesson_dir / "section_00_part_00.wav").exists()
        assert (lesson_dir / "section_01_part_00.wav").exists()

    def test_clear_tts_cache_section_with_generator_subdir(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        lang_dir = tmp_path / "1" / "ja"
        lang_dir.mkdir(parents=True)
        (lang_dir / "section_00_part_00.wav").write_bytes(b"x")
        gen_dir = lang_dir / "gemini"
        gen_dir.mkdir()
        (gen_dir / "section_00_part_00.wav").write_bytes(b"x")
        (gen_dir / "section_01_part_00.wav").write_bytes(b"x")

        clear_tts_cache(1, order_index=0, lang="ja")
        assert not (lang_dir / "section_00_part_00.wav").exists()
        assert not (gen_dir / "section_00_part_00.wav").exists()
        assert (gen_dir / "section_01_part_00.wav").exists()

    def test_clear_tts_cache_specific_generator(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        gemini_dir = tmp_path / "1" / "ja" / "gemini"
        claude_dir = tmp_path / "1" / "ja" / "claude"
        gemini_dir.mkdir(parents=True)
        claude_dir.mkdir(parents=True)
        (gemini_dir / "section_00_part_00.wav").write_bytes(b"x")
        (claude_dir / "section_00_part_00.wav").write_bytes(b"x")

        clear_tts_cache(1, lang="ja", generator="claude")
        assert not claude_dir.exists()
        assert (gemini_dir / "section_00_part_00.wav").exists()

    def test_clear_tts_cache_specific_generator_section(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        gen_dir = tmp_path / "1" / "ja" / "claude"
        gen_dir.mkdir(parents=True)
        (gen_dir / "section_00_part_00.wav").write_bytes(b"x")
        (gen_dir / "section_00_dlg_00.wav").write_bytes(b"x")
        (gen_dir / "section_01_part_00.wav").write_bytes(b"x")

        clear_tts_cache(1, order_index=0, lang="ja", generator="claude")
        assert not (gen_dir / "section_00_part_00.wav").exists()
        assert not (gen_dir / "section_00_dlg_00.wav").exists()
        assert (gen_dir / "section_01_part_00.wav").exists()

    def test_clear_tts_cache_nonexistent(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        clear_tts_cache(999)
        clear_tts_cache(999, generator="claude")

    def test_get_tts_cache_info(self, tmp_path, monkeypatch, test_db):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        monkeypatch.setattr("src.lesson_runner.PROJECT_DIR", tmp_path.parent)

        lesson = test_db.create_lesson("CacheInfoTest")
        lid = lesson["id"]
        test_db.add_lesson_section(lid, 0, "intro", "Hello")
        test_db.add_lesson_section(lid, 1, "explain", "World")

        cache_dir = tmp_path / str(lid) / "ja"
        cache_dir.mkdir(parents=True)
        (cache_dir / "section_00_part_00.wav").write_bytes(b"wavdata")

        info = get_tts_cache_info(lid)
        assert len(info) == 2
        assert info[0]["order_index"] == 0
        assert len(info[0]["parts"]) == 1
        assert info[0]["parts"][0]["part_index"] == 0
        assert info[0]["parts"][0]["size"] == 7
        assert info[1]["order_index"] == 1
        assert info[1]["parts"] == []

    def test_get_tts_cache_info_new_path(self, tmp_path, monkeypatch, test_db):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        monkeypatch.setattr("src.lesson_runner.PROJECT_DIR", tmp_path.parent)

        lesson = test_db.create_lesson("NewPathTest")
        lid = lesson["id"]
        test_db.add_lesson_section(lid, 0, "intro", "Hello", generator="claude")

        cache_dir = tmp_path / str(lid) / "ja" / "claude"
        cache_dir.mkdir(parents=True)
        (cache_dir / "section_00_part_00.wav").write_bytes(b"data")

        info = get_tts_cache_info(lid, generator="claude")
        assert len(info) == 1
        assert info[0]["order_index"] == 0
        assert len(info[0]["parts"]) == 1
        assert info[0]["parts"][0]["size"] == 4


class TestVersionedTtsCache:
    """バージョン別TTSキャッシュのテスト"""

    def test_cache_path_versioned(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        v2_dir = tmp_path / "1" / "ja" / "gemini" / "v2"
        v2_dir.mkdir(parents=True)
        v2_file = v2_dir / "section_00_part_00.wav"
        v2_file.write_bytes(b"v2data")

        p = _cache_path(1, 0, 0, version_number=2)
        assert p == v2_file

    def test_clear_tts_cache_specific_version(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        v1_dir = tmp_path / "1" / "ja" / "claude" / "v1"
        v2_dir = tmp_path / "1" / "ja" / "claude" / "v2"
        v1_dir.mkdir(parents=True)
        v2_dir.mkdir(parents=True)
        (v1_dir / "section_00_part_00.wav").write_bytes(b"v1")
        (v2_dir / "section_00_part_00.wav").write_bytes(b"v2")

        clear_tts_cache(1, lang="ja", generator="claude", version_number=2)
        assert (v1_dir / "section_00_part_00.wav").exists()
        assert not (v2_dir / "section_00_part_00.wav").exists()

    def test_clear_tts_cache_version_with_section(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        v1_dir = tmp_path / "1" / "ja" / "claude" / "v1"
        v1_dir.mkdir(parents=True)
        (v1_dir / "section_00_part_00.wav").write_bytes(b"x")
        (v1_dir / "section_01_part_00.wav").write_bytes(b"x")

        clear_tts_cache(1, order_index=0, lang="ja", generator="claude", version_number=1)
        assert not (v1_dir / "section_00_part_00.wav").exists()
        assert (v1_dir / "section_01_part_00.wav").exists()

    def test_clear_v1_also_clears_legacy(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        gen_dir = tmp_path / "1" / "ja" / "gemini"
        gen_dir.mkdir(parents=True)
        (gen_dir / "section_00_part_00.wav").write_bytes(b"legacy")
        v1_dir = gen_dir / "v1"
        v1_dir.mkdir()
        (v1_dir / "section_01_part_00.wav").write_bytes(b"v1")
        lang_dir = tmp_path / "1" / "ja"
        (lang_dir / "section_02_part_00.wav").write_bytes(b"old-legacy")

        clear_tts_cache(1, lang="ja", generator="gemini", version_number=1)
        assert not (gen_dir / "section_00_part_00.wav").exists()
        assert not (v1_dir / "section_01_part_00.wav").exists()
        assert not (lang_dir / "section_02_part_00.wav").exists()

    def test_clear_all_versions_none(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        gen_dir = tmp_path / "1" / "ja" / "claude"
        v1_dir = gen_dir / "v1"
        v2_dir = gen_dir / "v2"
        v1_dir.mkdir(parents=True)
        v2_dir.mkdir(parents=True)
        (v1_dir / "section_00_part_00.wav").write_bytes(b"v1")
        (v2_dir / "section_00_part_00.wav").write_bytes(b"v2")

        clear_tts_cache(1, lang="ja", generator="claude", version_number=None)
        assert not gen_dir.exists()

    def test_get_tts_cache_info_versioned(self, tmp_path, monkeypatch, test_db):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        monkeypatch.setattr("src.lesson_runner.PROJECT_DIR", tmp_path.parent)

        lesson = test_db.create_lesson("VersionedCacheTest")
        lid = lesson["id"]
        test_db.add_lesson_section(lid, 0, "intro", "Hello", version_number=2)

        cache_dir = tmp_path / str(lid) / "ja" / "gemini" / "v2"
        cache_dir.mkdir(parents=True)
        (cache_dir / "section_00_part_00.wav").write_bytes(b"v2wav")

        info = get_tts_cache_info(lid, version_number=2)
        assert len(info) == 1
        assert info[0]["order_index"] == 0
        assert len(info[0]["parts"]) == 1
        assert info[0]["parts"][0]["size"] == 5

    def test_get_tts_cache_info_v1_legacy(self, tmp_path, monkeypatch, test_db):
        monkeypatch.setattr("src.lesson_runner.LESSON_AUDIO_DIR", tmp_path)
        monkeypatch.setattr("src.lesson_runner.PROJECT_DIR", tmp_path.parent)

        lesson = test_db.create_lesson("LegacyCacheTest")
        lid = lesson["id"]
        test_db.add_lesson_section(lid, 0, "intro", "Hello")

        cache_dir = tmp_path / str(lid) / "ja"
        cache_dir.mkdir(parents=True)
        (cache_dir / "section_00_part_00.wav").write_bytes(b"legacy")

        info = get_tts_cache_info(lid, version_number=1)
        assert len(info) == 1
        assert len(info[0]["parts"]) == 1
