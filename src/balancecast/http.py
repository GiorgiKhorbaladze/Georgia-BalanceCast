"""Polite HTTP client: timeouts, bounded retries with backoff, rate limiting, type checks."""
from __future__ import annotations

import time
from dataclasses import dataclass

import requests

USER_AGENT = "BalanceCast-data-pipeline/0.1 (independent research project)"


class FetchError(RuntimeError):
    pass


@dataclass
class HttpClient:
    timeout: float = 60.0
    retries: int = 3
    backoff: float = 2.0
    min_interval: float = 1.0  # seconds between requests to the same site
    session: requests.Session | None = None

    def __post_init__(self):
        self.session = self.session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._last = 0.0

    def get(self, url: str) -> requests.Response:
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = self.session.get(url, timeout=self.timeout)
                if r.status_code in (429, 500, 502, 503, 504):
                    raise FetchError(f"HTTP {r.status_code} for {url}")
                r.raise_for_status()
                return r
            except (requests.RequestException, FetchError) as exc:
                last_exc = exc
                if attempt < self.retries:
                    time.sleep(self.backoff * (2 ** attempt))
        raise FetchError(f"failed after {self.retries + 1} attempts: {url}: {last_exc}")

    def get_json(self, url: str):
        return self.get(url).json()


def sniff_type(content: bytes) -> str:
    if content.startswith(b"%PDF-"):
        return "pdf"
    if content.startswith(b"PK\x03\x04"):
        return "xlsx"  # or other OOXML/zip
    if content.startswith(b"\xd0\xcf\x11\xe0"):
        return "xls"
    head = content[:512].lstrip().lower()
    if head.startswith(b"<!doctype html") or head.startswith(b"<html"):
        return "html"
    return "unknown"
