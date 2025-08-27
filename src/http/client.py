import time
import typing as t
import requests

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) EventScraper/1.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ja-JP,ja;q=0.9,en-US;q=0.8,en;q=0.7",
    "Connection": "keep-alive",
}

class HttpClient:
    """Thin wrapper around requests with retry and backoff.

    Designed for clarity and testability; avoid global session side-effects.
    """

    def __init__(
        self,
        timeout_seconds: float = 10.0,
        max_attempts: int = 2,
        backoff_seconds: float = 1.5,
        default_headers: t.Optional[dict] = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts
        self.backoff_seconds = backoff_seconds
        self.default_headers = {**DEFAULT_HEADERS, **(default_headers or {})}

    def get_text(self, url: str, headers: t.Optional[dict] = None) -> str:
        last_err: t.Optional[BaseException] = None
        merged_headers = {**self.default_headers, **(headers or {})}
        for attempt in range(1, self.max_attempts + 1):
            try:
                resp = requests.get(url, timeout=self.timeout_seconds, headers=merged_headers)
                resp.raise_for_status()
                return resp.text
            except Exception as exc:  # noqa: BLE001 broad to log and retry
                last_err = exc
                if attempt >= self.max_attempts:
                    break
                time.sleep(self.backoff_seconds)
        assert last_err is not None
        raise last_err
