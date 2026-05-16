"""lesson_generator/generator.py のテスト"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.lesson_generator import generator


class TestGenerateLessonSections:
    """generate_lesson_sections のテスト"""

    def _mock_lesson(self, lesson_id=1):
        return {"id": lesson_id, "name": "テスト授業", "category": "", "extracted_text": ""}

    def _mock_sources(self):
        return [{"source_type": "image", "file_path": "resources/images/lessons/1/slide.png"}]

    def _valid_response(self):
        return json.dumps({
            "sections": [
                {
                    "section_type": "introduction",
                    "title": "導入",
                    "content": "こんにちは",
                    "tts_text": "こんにちは",
                    "display_text": "導入",
                    "emotion": "excited",
                    "dialogues": [{"speaker": "teacher", "content": "こんにちは", "tts_text": "こんにちは", "emotion": "excited"}],
                    "display_properties": {"maxHeight": 25, "fontSize": 1.8},
                }
            ],
            "plan_summary": "テスト授業のサマリー",
        })

    @pytest.mark.asyncio
    async def test_lesson_not_found_raises(self):
        with patch("src.lesson_generator.generator.db") as mock_db:
            mock_db.get_lesson.return_value = None
            with pytest.raises(ValueError, match="授業が見つかりません"):
                await generator.generate_lesson_sections(999, "ja")

    @pytest.mark.asyncio
    async def test_generates_sections(self):
        mock_response = MagicMock()
        mock_response.text = self._valid_response()
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response

        with patch("src.lesson_generator.generator.db") as mock_db, \
             patch("src.lesson_generator.generator.get_client", return_value=mock_client), \
             patch("src.lesson_generator.generator.get_lesson_characters", return_value={"teacher": None, "student": None}), \
             patch("src.lesson_generator.generator._build_image_parts", return_value=[]), \
             patch("src.lesson_generator.generator._load_prompt", return_value="prompt text"):
            mock_db.get_lesson.return_value = self._mock_lesson()
            mock_db.get_lesson_sources.return_value = []

            result = await generator.generate_lesson_sections(1, "ja")

        assert "sections" in result
        assert len(result["sections"]) == 1
        assert result["sections"][0]["section_type"] == "introduction"
        assert result["plan_summary"] == "テスト授業のサマリー"
        assert "prompt" in result
        assert "raw_output" in result

    @pytest.mark.asyncio
    async def test_empty_sections_raises(self):
        mock_response = MagicMock()
        mock_response.text = json.dumps({"sections": [], "plan_summary": ""})
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response

        with patch("src.lesson_generator.generator.db") as mock_db, \
             patch("src.lesson_generator.generator.get_client", return_value=mock_client), \
             patch("src.lesson_generator.generator.get_lesson_characters", return_value={"teacher": None, "student": None}), \
             patch("src.lesson_generator.generator._build_image_parts", return_value=[]), \
             patch("src.lesson_generator.generator._load_prompt", return_value="prompt text"):
            mock_db.get_lesson.return_value = self._mock_lesson()
            mock_db.get_lesson_sources.return_value = []

            with pytest.raises(ValueError, match="セクションが生成されませんでした"):
                await generator.generate_lesson_sections(1, "ja")

    @pytest.mark.asyncio
    async def test_invalid_json_response_raises(self):
        mock_response = MagicMock()
        mock_response.text = "これはJSONではありません"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response

        with patch("src.lesson_generator.generator.db") as mock_db, \
             patch("src.lesson_generator.generator.get_client", return_value=mock_client), \
             patch("src.lesson_generator.generator.get_lesson_characters", return_value={"teacher": None, "student": None}), \
             patch("src.lesson_generator.generator._build_image_parts", return_value=[]), \
             patch("src.lesson_generator.generator._load_prompt", return_value="prompt text"):
            mock_db.get_lesson.return_value = self._mock_lesson()
            mock_db.get_lesson_sources.return_value = []

            with pytest.raises(ValueError, match="JSONとしてパースできませんでした"):
                await generator.generate_lesson_sections(1, "ja")

    @pytest.mark.asyncio
    async def test_english_mode(self):
        mock_response = MagicMock()
        mock_response.text = self._valid_response()
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response

        with patch("src.lesson_generator.generator.db") as mock_db, \
             patch("src.lesson_generator.generator.get_client", return_value=mock_client), \
             patch("src.lesson_generator.generator.get_lesson_characters", return_value={"teacher": None, "student": None}), \
             patch("src.lesson_generator.generator._build_image_parts", return_value=[]), \
             patch("src.lesson_generator.generator._load_prompt", return_value="prompt text"):
            mock_db.get_lesson.return_value = self._mock_lesson()
            mock_db.get_lesson_sources.return_value = []

            result = await generator.generate_lesson_sections(1, "en")

        assert "英語" in result["prompt"]["user"]
