from __future__ import annotations
from pathlib import Path
from urllib.parse import urlparse
import json
import yaml
from datetime import datetime
import sys

# Ensure project root is on sys.path so we can import src.*
ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from src.http.client import HttpClient  # noqa: E402
from src.parsing.extract import extract_links  # noqa: E402


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def main() -> None:
    config_dir = ROOT / "config"
    app_cfg = load_yaml(config_dir / "app.yaml")
    sources = load_yaml(config_dir / "sources.yaml")
    rules_path = config_dir / "rules.json"

    if not rules_path.exists():
        print("rules.json not found.")
        sys.exit(1)
    rules = json.loads(rules_path.read_text(encoding="utf-8"))

    http = HttpClient(
        timeout_seconds=float(app_cfg.get("request_timeout_sec", 10)),
        max_attempts=int(app_cfg.get("retry", {}).get("max_attempts", 2)),
        backoff_seconds=float(app_cfg.get("retry", {}).get("backoff_sec", 1.5)),
        default_headers={"User-Agent": app_cfg.get("user_agent")} if app_cfg.get("user_agent") else None,
    )

    print(f"[INFO] Validation started at {datetime.now().isoformat()}")

    def get_site_rules(domain: str) -> dict:
        return rules.get(domain, rules.get("default", {}))

    any_issue = False

    for area, url_list in (sources or {}).items():
        print(f"\n=== Area: {area} ===")
        for url in url_list or []:
            domain = urlparse(url).netloc
            site_rules = get_site_rules(domain)
            lp = site_rules.get("list_page", {})
            el = lp.get("event_links", {})
            selector = el.get("selector")
            attribute = el.get("attribute", "href")
            filter_pat = el.get("filter")

            if not selector:
                print(f"[WARN] No selector defined for domain={domain}. rules.json may be incomplete.")
                any_issue = True

            try:
                html = http.get_text(url)
            except Exception as e:
                print(f"[ERROR] Fetch failed: {url}: {e}")
                any_issue = True
                continue

            links = extract_links(html, url, site_rules)
            print(f"[OK] {url}")
            print(f"     domain={domain}")
            print(f"     selector={selector!r}, attribute={attribute!r}, filter={filter_pat!r}")
            print(f"     extracted_links={len(links)}")
            for i, link in enumerate(links[:10]):
                print(f"       - {i+1:02d}: {link}")

            if len(links) == 0:
                print("[WARN] No links extracted; confirm selector/filter against current markup.")
                any_issue = True

    print("\n[INFO] Validation finished.")
    sys.exit(1 if any_issue else 0)


if __name__ == "__main__":
    main()
