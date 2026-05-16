"""アプリ内授業スクリプト自動生成"""

import logging
from pathlib import Path

from google.genai import types

from src import db
from .utils import (
    get_client,
    _get_model,
    _parse_json_response,
    _build_image_parts,
    get_lesson_characters,
    _format_character_for_prompt,
)
from .improver import _load_prompt

logger = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent


async def generate_lesson_sections(lesson_id: int, lang: str = "ja") -> dict:
    """教材から授業セクションを自動生成する。

    Returns:
        {"sections": [...], "plan_summary": str, "prompt": {...}, "raw_output": str}
    """
    lesson = db.get_lesson(lesson_id)
    if not lesson:
        raise ValueError(f"授業が見つかりません: lesson_id={lesson_id}")

    sources = db.get_lesson_sources(lesson_id)

    # 画像ソース → Gemini Part
    image_paths = [
        str(PROJECT_DIR / s["file_path"])
        for s in sources
        if s.get("source_type") == "image" and s.get("file_path")
    ]
    image_parts = _build_image_parts(image_paths)

    # URL ソース
    url_texts = [
        s.get("url", "") for s in sources
        if s.get("source_type") == "url" and s.get("url")
    ]

    # キャラクター情報
    chars = get_lesson_characters()
    en = lang != "ja"
    char_text = ""
    if chars.get("teacher"):
        char_text += _format_character_for_prompt(chars["teacher"], "teacher", en) + "\n\n"
    if chars.get("student"):
        char_text += _format_character_for_prompt(chars["student"], "student", en) + "\n\n"

    lesson_name = lesson.get("name", "")
    category = lesson.get("category", "")
    extracted_text = lesson.get("extracted_text", "") or ""

    generation_prompt = _load_prompt("lesson_generate.md")

    # ユーザープロンプト構築
    user_parts = [
        f"## 授業情報\n- ID: {lesson_id}\n- 名前: {lesson_name}"
        + (f"\n- カテゴリ: {category}" if category else "")
        + f"\n- 言語モード: {'英語' if en else '日本語'}"
    ]

    if char_text:
        user_parts.append(f"## キャラクター設定\n\n{char_text}")

    if extracted_text:
        user_parts.append(f"## 抽出済みテキスト\n\n{extracted_text[:5000]}")

    if url_texts:
        user_parts.append("## URL教材\n\n" + "\n".join(url_texts[:5]))

    if image_parts:
        user_parts.append(f"## 教材画像（{len(image_parts)}枚）\n\n上記の画像を読み取り、授業スクリプトを生成してください。")
    elif not extracted_text and not url_texts:
        user_parts.append("## 注意\n教材が見つかりません。授業の基本構成のみ生成してください。")

    user_parts.append("上記の教材に基づき、以下のワークフローに従って授業スクリプトを生成してください。")

    user_prompt = "\n\n".join(user_parts)

    # Gemini 呼び出し（画像 + テキスト）
    parts = [*image_parts, types.Part(text=f"{generation_prompt}\n\n---\n\n{user_prompt}")]

    client = get_client()
    response = client.models.generate_content(
        model=_get_model(),
        contents=[
            types.Content(role="user", parts=parts),
        ],
        config=types.GenerateContentConfig(
            temperature=0.7,
            max_output_tokens=32768,
        ),
    )

    raw = response.text
    logger.info("[generator] 生成完了: lesson_id=%d, chars=%d", lesson_id, len(raw))

    parsed = _parse_json_response(raw)
    if not isinstance(parsed, dict):
        raise ValueError(f"AIの出力をJSONとしてパースできませんでした: {raw[:300]}")

    sections = parsed.get("sections", [])
    plan_summary = parsed.get("plan_summary", "")

    if not sections:
        raise ValueError("セクションが生成されませんでした")

    return {
        "sections": sections,
        "plan_summary": plan_summary,
        "prompt": {
            "system": generation_prompt,
            "user": user_prompt,
        },
        "raw_output": raw,
    }
