from __future__ import annotations
import os
import json
from typing import Dict
from textwrap import dedent

try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None  # type: ignore

SYSTEM_PROMPT = dedent(
    """
    あなたは日本語のWebページからイベント情報を要約抽出するアシスタントです。
    入力はイベント詳細ページのプレーンテキストです。以下のJSONキーで厳密に出力してください。
    - event_title: イベント名（簡潔に）。
    - event_date: 開催日または期間（例: 2025-08-20 〜 2025-08-27 または 2025-08-20）。
    - location: 住所のみ（都道府県からの住所表記、建物名は含んでもよいが余計な文言は除外）。
    - description: 200文字以内でイベントの要点のみ。
    注意:
    - 天気、広告、規約、SNS文言は除外してください。
    - 不明な場合は "不明" と出力してください。
    出力はJSONのみで返してください。
    """
)


def use_llm_extract(plain_text: str) -> Dict[str, str]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or OpenAI is None:
        return {}
    client = OpenAI(api_key=api_key)
    prompt = dedent(
        f"""
        以下はイベントページの本文テキストです。ここからイベント情報のみ抽出してください。\n\n---\n{plain_text}\n---
        """
    )
    try:
        chat = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        content = chat.choices[0].message.content or "{}"
        data = json.loads(content)
        return {
            "event_title": data.get("event_title") or "",
            "event_date": data.get("event_date") or "",
            "location": data.get("location") or "",
            "description": data.get("description") or "",
        }
    except Exception:
        return {}
