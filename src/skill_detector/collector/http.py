"""HTTP with retries. Every collector gets a `get` function, so tests can pass a fake one."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import requests

from .config import USER_AGENT

RETRY_STATUS = {429, 500, 502, 503, 504}
BACKOFF_S = (5, 20, 60)  # waits before attempts 2, 3, 4

Get = Callable[..., Any]  # get(url, params=None, headers=None, as_text=False) -> json or text


class HttpError(RuntimeError):
    def __init__(self, status: int, url: str, body: str = ""):
        super().__init__(f"HTTP {status} for {url} {body[:200]}")
        self.status = status


def make_get(sleep: Callable[[float], None] = time.sleep, timeout: float = 60) -> Get:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT

    def get(url: str, params: dict | None = None, headers: dict | None = None, as_text=False):
        last: Exception | None = None
        for attempt in range(len(BACKOFF_S) + 1):
            if attempt:
                sleep(BACKOFF_S[attempt - 1])
            try:
                r = session.get(url, params=params, headers=headers, timeout=timeout)
            except requests.RequestException as e:  # network trouble: retry
                last = e
                continue
            if r.status_code == 200:
                return r.text if as_text else r.json()
            last = HttpError(r.status_code, url, r.text)
            if r.status_code not in RETRY_STATUS:
                raise last
        raise last  # type: ignore[misc]

    return get
