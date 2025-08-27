import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

class CacheStore:
    """JSON-backed cache for page content hashes and timestamps."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._data: Dict[str, Any] = {}
        self._loaded = False

    def load(self) -> None:
        if self._loaded:
            return
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                self._data = {}
        self._loaded = True

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_hash(self, url: str) -> str | None:
        self.load()
        entry = self._data.get(url)
        return entry.get("hash") if isinstance(entry, dict) else None

    def set_hash(self, url: str, content_hash: str) -> None:
        self.load()
        self._data[url] = {"hash": content_hash, "last_checked": datetime.now().isoformat()}

    @staticmethod
    def compute_md5(normalized_text: str) -> str:
        return hashlib.md5(normalized_text.encode("utf-8")).hexdigest()
