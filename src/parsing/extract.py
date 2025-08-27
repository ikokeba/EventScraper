from __future__ import annotations
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
import re
from typing import Dict, List, Tuple, Optional

TEXT_SEPARATOR = " "

def normalize_text(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()

def get_domain(url: str) -> str:
    return urlparse(url).netloc

def extract_links(list_html: str, base_url: str, site_rules: Dict) -> List[str]:
    soup = BeautifulSoup(list_html, "html.parser")
    selector = site_rules.get("list_page", {}).get("event_links", {}).get("selector")
    attribute = site_rules.get("list_page", {}).get("event_links", {}).get("attribute", "href")
    filter_pattern = site_rules.get("list_page", {}).get("event_links", {}).get("filter")
    if not selector:
        return []
    links: List[str] = []
    for elem in soup.select(selector):
        href = elem.get(attribute)
        if not href:
            continue
        if filter_pattern and not re.search(filter_pattern, href):
            continue
        links.append(urljoin(base_url, href))
    return sorted(set(links))

def compute_text_hash(html: str) -> str:
    from src.cache.store import CacheStore
    soup = BeautifulSoup(html, "html.parser")
    normalized = soup.get_text(separator=TEXT_SEPARATOR, strip=True)
    return CacheStore.compute_md5(normalized)

def extract_detail(detail_html: str, page_url: str, site_rules: Dict, extract_date: str) -> Dict:
    soup = BeautifulSoup(detail_html, "html.parser")
    detail_rules = site_rules.get("detail_page", {})

    def get_field(field: str) -> str:
        rule = detail_rules.get(field, {})
        selector = rule.get("selector")
        attribute = rule.get("attribute", "text")
        pattern = rule.get("regex")
        if not selector:
            return "不明"
        elements = soup.select(selector)
        if not elements:
            return "不明"
        value = (elements[0].get(attribute) if attribute != "text" else elements[0].get_text()) or ""
        value = normalize_text(value)
        if pattern:
            m = re.search(pattern, value)
            value = m.group(0) if m else "不明"
        return value if value else "不明"

    raw_title = get_field("event_title")
    raw_date = get_field("event_date")
    raw_location = get_field("location")
    raw_description = get_field("description")

    body_text = normalize_text(soup.get_text(" ", strip=True))
    domain = get_domain(page_url)

    # Title cleanup: strip trailing generic suffixes like "の基本情報"
    title = re.sub(r"の基本情報$", "", raw_title)

    # Date normalization to ISO (YYYY-MM-DD or range with ~)
    date_token = r"(?:(?:\d{4})[\-/年]\d{1,2}[\-/月]\d{1,2}日?)"
    date_range = rf"{date_token}(?:\s*[〜~\-]\s*{date_token})?"
    normalized_date = "不明"
    for pat in [rf"(?:開催日|開催期間|開催日時|期間|会期|日時)[:：]?\s*({date_range})", date_range]:
        m = re.search(pat, body_text if pat != date_range else raw_date) or re.search(pat, body_text)
        if m:
            extracted = m.group(1) if m.lastindex else m.group(0)
            # unify to YYYY/MM/DD and ~ separator
            extracted = extracted.replace("年", "/").replace("月", "/").replace("日", "")
            extracted = re.sub(r"[\-~〜]", "~", extracted)
            # zero-pad month/day
            def zp(x: str) -> str:
                parts = x.split("/")
                return f"{parts[0]}/{int(parts[1]):02d}/{int(parts[2]):02d}"
            if "~" in extracted:
                a, b = [p.strip() for p in extracted.split("~", 1)]
                try:
                    normalized_date = f"{zp(a)}~{zp(b)}"
                except Exception:
                    normalized_date = extracted
            else:
                try:
                    normalized_date = zp(extracted)
                except Exception:
                    normalized_date = extracted
            break

    # Location normalization: prefer explicit address tokens, trim building/station tails
    normalized_location = raw_location
    addr_match = re.search(r"(?:場所の住所|所在地|住所|会場|場所)[:：]?\s*([^\s].{3,200})", body_text)
    if addr_match:
        normalized_location = normalize_text(addr_match.group(1))
    # remove leading labels
    normalized_location = re.sub(r"^(の住所|場所の住所)\s*", "", normalized_location)
    # cut at common noisy tokens
    normalized_location = re.split(r"(最寄り駅|トップ|詳細データ|料金|地図|その他の|イベント|駅\(|駅\（)", normalized_location)[0]
    # remove region prefix like '関西 '
    normalized_location = re.sub(r"^(関西|近畿)\s+", "", normalized_location)
    # compress spaces and trim punctuation
    normalized_location = normalize_text(normalized_location).strip(" ,，。・：:")

    # Description normalization
    description = raw_description
    meta = soup.select_one("meta[name='description']")
    if meta:
        content = normalize_text(meta.get("content") or "")
        if content:
            description = content
    if not description or description == "不明" or len(description) < 20:
        for sel in ["article p", ".article-body p", ".event-detail p", ".content p", "p"]:
            p = soup.select_one(sel)
            if not p:
                continue
            txt = normalize_text(p.get_text())
            if len(txt) >= 20 and all(k not in txt for k in ["週間天気", "おすすめ", "特集をもっと見る"]):
                description = txt
                break
    # Walkerplus特有の末尾定型を短縮（最初の文に絞る）
    if domain.endswith("walkerplus.com") and description:
        m = re.match(r"(.+?[。.!?！？])", description)
        if m:
            description = m.group(1)
        description = re.sub(r"のイベント情報です。.*$", "。", description)
        description = normalize_text(description)

    if not description or len(description) < 10:
        description = title

    record = {
        "event_title": title,
        "event_date": normalized_date,
        "location": normalized_location,
        "description": description,
        "page_url": page_url,
        "extract_date": extract_date,
        "site_name": domain,
    }

    # LLM fallback: overwrite aggressively if any field is low quality
    try:
        from src.parsing.quality import is_low_quality_record
        if is_low_quality_record(record):
            from src.parsing.llm_fallback import use_llm_extract
            llm = use_llm_extract(body_text)
            if llm:
                record["event_title"] = llm.get("event_title") or record["event_title"]
                record["event_date"] = llm.get("event_date") or record["event_date"]
                record["location"] = llm.get("location") or record["location"]
                record["description"] = llm.get("description") or record["description"]
    except Exception:
        pass

    return record
