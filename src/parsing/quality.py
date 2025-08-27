from __future__ import annotations
from typing import Dict
import re

def contains_noise(text: str) -> bool:
    noise = [
        "週間天気",
        "おすすめ",
        "特集をもっと見る",
        "注目TOPICS",
        "Facebook",
        "X特定商取引法",
        "Copyright",
        "会員の方へ",
    ]
    return any(tok in text for tok in noise)


def is_suspicious_title(title: str) -> bool:
    if not title or title == "不明":
        return True
    if len(title) > 120:
        return True
    if "基本情報" in title:
        return True
    return False


def is_bad_date(date_text: str) -> bool:
    if not date_text or date_text == "不明":
        return True
    # If too long or contains obvious weather/news tokens
    if len(date_text) > 40:
        return True
    if contains_noise(date_text) or "発表" in date_text:
        return True
    return False


def is_bad_location(location: str) -> bool:
    if not location or location == "不明":
        return True
    if len(location) > 80:
        return True
    # Contains obviously non-address tokens
    if re.search(r"(交通|アクセス|問い合わせ先|予約ページ|Tel|電話|公式サイト)", location):
        return True
    return False


def is_bad_description(desc: str) -> bool:
    if not desc or desc == "不明":
        return True
    if len(desc) < 20:
        return True
    if contains_noise(desc):
        return True
    return False


def is_low_quality_record(rec: Dict[str, str]) -> bool:
    return (
        is_suspicious_title(rec.get("event_title", ""))
        or is_bad_date(rec.get("event_date", ""))
        or is_bad_location(rec.get("location", ""))
        or is_bad_description(rec.get("description", ""))
    )
