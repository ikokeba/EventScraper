from __future__ import annotations
from pathlib import Path
from urllib.parse import urlparse, urljoin
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from src.http.client import HttpClient  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

LIST_URLS = [
    "https://iko-yo.net/facilities?prefecture_ids%5B%5D=27",
    "https://iko-yo.net/facilities?prefecture_ids%5B%5D=28",
]


def find_event_links(html: str, base: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []
    for a in soup.select("a[href]"):
        href = a.get("href") or ""
        if re.search(r"/events/\d+", href):
            links.append(urljoin(base, href))
    return sorted(set(links))


def sniff_detail_fields(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.select_one("h1") or soup.select_one("h1.article-title") or soup.title)
    title_text = (title.get_text(strip=True) if title else "")
    meta_desc = soup.select_one("meta[name='description']")
    desc_text = (meta_desc.get("content") if meta_desc else "")
    # Attempt to find date/location lines
    body_text = soup.get_text(" ", strip=True)
    date_line = ""
    for pat in [r"\d{4}年\d{1,2}月\d{1,2}日[\s\S]*?", r"開催日[^\n]{0,40}\d{1,2}月", r"開催期間[^\n]{0,60}"]:
        m = re.search(pat, body_text)
        if m:
            date_line = m.group(0)
            break
    location_line = ""
    for pat in [r"(会場|場所|住所)[^\n]{0,60}"]:
        m = re.search(pat, body_text)
        if m:
            location_line = m.group(0)
            break
    return {
        "title": title_text,
        "description_meta": desc_text,
        "date_hint": date_line,
        "location_hint": location_line,
    }


def main() -> None:
    http = HttpClient()
    for url in LIST_URLS:
        print(f"[LIST] {url}")
        html = http.get_text(url)
        ev_links = find_event_links(html, url)
        print(f"  events_links_detected={len(ev_links)}")
        for i, l in enumerate(ev_links[:5]):
            print(f"    - {i+1:02d}: {l}")
        # probe first event detail
        if ev_links:
            d_html = http.get_text(ev_links[0])
            sniff = sniff_detail_fields(d_html)
            print("  [DETAIL SNIFF]")
            for k, v in sniff.items():
                print(f"    {k}: {v[:200]}")


if __name__ == "__main__":
    main()
