from __future__ import annotations
import argparse
from datetime import datetime
from pathlib import Path
import yaml
from urllib.parse import urlparse

from src.http.client import HttpClient
from src.rules.loader import RulesLoader
from src.cache.store import CacheStore
from src.parsing.extract import extract_links, extract_detail, compute_text_hash
from src.output.csv_writer import CsvWriter


def load_app_config(config_dir: Path) -> dict:
    app_yaml = config_dir / "app.yaml"
    if app_yaml.exists():
        return yaml.safe_load(app_yaml.read_text(encoding="utf-8")) or {}
    return {}


def load_sources(config_dir: Path, area: str | None, all_areas: bool) -> list[str]:
    src_yaml = config_dir / "sources.yaml"
    if not src_yaml.exists():
        return []
    data = yaml.safe_load(src_yaml.read_text(encoding="utf-8")) or {}
    if all_areas:
        urls: list[str] = []
        for _, lst in data.items():
            urls.extend(lst or [])
        return urls
    if area:
        return list(data.get(area, []) or [])
    return []


def filename_from_pattern(pattern: str, now: datetime) -> str:
    # Supports {datetime:%Y%m%d_%H%M%S}
    import re
    def repl(match: re.Match[str]) -> str:
        fmt = match.group(1)
        return now.strftime(fmt)
    return re.sub(r"\{datetime:%([^}]+)\}", repl, pattern)


def main() -> None:
    parser = argparse.ArgumentParser(description="EventScraper CLI")
    parser.add_argument("--area", type=str, default=None, help="sources.yaml key to run")
    parser.add_argument("--all", action="store_true", help="run all areas")
    parser.add_argument("--config", type=str, default="config", help="config directory")
    parser.add_argument("--out", type=str, default=None, help="override output directory")
    parser.add_argument("--force", action="store_true", help="re-extract all detail pages ignoring cache")
    args = parser.parse_args()

    config_dir = Path(args.config)
    app_cfg = load_app_config(config_dir)

    http_cfg = {
        "timeout_seconds": float(app_cfg.get("request_timeout_sec", 10)),
        "max_attempts": int(app_cfg.get("retry", {}).get("max_attempts", 2)),
        "backoff_seconds": float(app_cfg.get("retry", {}).get("backoff_sec", 1.5)),
    }
    user_agent = app_cfg.get("user_agent")
    headers = {"User-Agent": user_agent} if user_agent else None

    http = HttpClient(**http_cfg, default_headers=headers)

    rules_loader = RulesLoader(config_dir / "rules.json")
    cache = CacheStore(Path("var/cache.json"))

    # Load source map for per-area outputs
    src_yaml_path = config_dir / "sources.yaml"
    if not src_yaml_path.exists():
        print("No source URLs provided. Check config/sources.yaml.")
        return
    source_map = yaml.safe_load(src_yaml_path.read_text(encoding="utf-8")) or {}

    if args.area:
        source_map = {args.area: source_map.get(args.area, [])}
    elif not args.all:
        print("Specify --area <name> or --all")
        return

    now = datetime.now()
    extract_date = now.strftime("%Y-%m-%d")

    total_records = 0

    for area_name, urls in source_map.items():
        if not urls:
            continue
        records: list[dict] = []

        for list_url in urls:
            try:
                list_html = http.get_text(list_url)
            except Exception as e:
                print(f"[WARN] List fetch failed: {list_url}: {e}")
                continue
            list_hash = compute_text_hash(list_html)
            prev = cache.get_hash(list_url)
            # Always extract links; use cache only to avoid reprocessing detail pages
            rules_for_domain = rules_loader.get_rules_for_domain(urlparse(list_url).netloc)
            links = extract_links(list_html, list_url, rules_for_domain)
            cache.set_hash(list_url, list_hash)
            cache.set_hash(list_url, list_hash)

            for link in links:
                try:
                    detail_html = http.get_text(link)
                except Exception as e:
                    print(f"[WARN] Detail fetch failed: {link}: {e}")
                    records.append({
                        "event_title": "取得失敗",
                        "event_date": "取得失敗",
                        "location": "取得失敗",
                        "description": "取得失敗",
                        "page_url": link,
                        "extract_date": extract_date,
                        "site_name": urlparse(link).netloc,
                    })
                    continue

                detail_hash = compute_text_hash(detail_html)
                prev_detail = cache.get_hash(link)
                if prev_detail == detail_hash and not args.force:
                    continue

                site_rules = rules_loader.get_rules_for_domain(urlparse(link).netloc)
                rec = extract_detail(detail_html, link, site_rules, extract_date)
                records.append(rec)
                cache.set_hash(link, detail_hash)

        # Write per-area CSV
        csv_cfg = app_cfg.get("csv", {})
        base_out = Path(args.out) if args.out else Path(csv_cfg.get("output_dir", "var/results"))
        out_dir = base_out / area_name
        filename = filename_from_pattern(csv_cfg.get("filename_pattern", "event_info_{datetime:%Y%m%d_%H%M%S}.csv"), now)
        writer = CsvWriter(
            output_dir=out_dir,
            filename=filename,
            encoding=csv_cfg.get("encoding", "utf-8-sig"),
            delimiter=csv_cfg.get("delimiter", ","),
            quote=csv_cfg.get("quote", "minimal"),
            escapechar=csv_cfg.get("escapechar") or None,
            lineterminator=csv_cfg.get("lineterminator", "CRLF"),
            header=bool(csv_cfg.get("header", True)),
            columns=list(csv_cfg.get("columns", [])) or None,
            null_value=csv_cfg.get("null_value", ""),
            max_description_chars=csv_cfg.get("max_description_chars", 2000),
            normalize_whitespace=bool(csv_cfg.get("normalize_whitespace", True)),
        )
        out_path = writer.write(records)
        print(f"[{area_name}] Wrote {len(records)} records to {out_path}")
        total_records += len(records)

    cache.save()
    print(f"Total records: {total_records}")


if __name__ == "__main__":
    main()
