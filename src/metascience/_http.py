"""Shared JSON-over-HTTP client with retries and a disk cache."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from . import __version__

RETRY_STATUS = (429, 500, 502, 503, 504)
#: Longest wait, in seconds, that a source can ask for before the request is given up.
LONGEST_WAIT = 60


class APIError(RuntimeError):
    """Raised when a web API keeps failing or answers with an error."""


class JSONClient:
    """Base client: GET JSON with retries, ``Retry-After`` support and caching.

    Parameters
    ----------
    cache_dir:
        Folder where answers are stored as JSON. ``None`` turns caching off.
    max_age:
        Ignore cached answers older than this many seconds. ``None`` keeps them forever.
    max_retries:
        Attempts per request for timeouts, 429 and 5xx answers.
    timeout:
        Seconds before a request times out.
    session:
        Optional :class:`requests.Session` (useful in tests).
    """

    base_url: str = ""
    error_class: type[APIError] = APIError

    def __init__(
        self,
        cache_dir: str | Path | None = ".metascience_cache",
        max_age: float | None = None,
        max_retries: int = 5,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.max_age = max_age
        self.max_retries = max_retries
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", f"metascience-python/{__version__}")
        #: UTC time (ISO 8601) when the last answer was retrieved from the API.
        self.last_retrieved: str | None = None

    def _cache_path(self, endpoint: str, params: dict[str, Any]) -> Path | None:
        if self.cache_dir is None:
            return None
        key = json.dumps([self.base_url, endpoint, sorted(params.items())], default=str)
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
        return self.cache_dir / f"{digest}.json"

    def _read_cache(self, path: Path | None) -> dict[str, Any] | None:
        if path is None or not path.exists():
            return None
        if self.max_age is not None and time.time() - path.stat().st_mtime > self.max_age:
            return None
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:  # half written by an interrupted run: ask again
            return None
        if isinstance(stored, dict) and "_retrieved" in stored and "data" in stored:
            self.last_retrieved = stored["_retrieved"]
            return stored["data"]
        # Cache written by metascience 0.1: the answer itself, no timestamp.
        self.last_retrieved = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
        return stored

    def get_json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        private_params: dict[str, Any] | None = None,
        missing_ok: bool = False,
    ) -> dict[str, Any] | None:
        """GET ``base_url/endpoint`` and return the decoded JSON.

        ``private_params`` (API keys, e-mail addresses) are sent but never used
        in the cache key nor written to disk. With ``missing_ok`` a 404 returns
        ``None`` instead of raising.
        """
        params = dict(params or {})
        cache_path = self._cache_path(endpoint, params)
        cached = self._read_cache(cache_path)
        if cached is not None:
            return cached

        query = {**params, **{k: v for k, v in (private_params or {}).items() if v}}
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        last_error = ""
        for attempt in range(self.max_retries):
            wait = min(2**attempt, 30)
            try:
                response = self.session.get(url, params=query, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = _hide(str(exc), private_params)
            else:
                data = None
                if response.status_code == 200:
                    try:
                        data = response.json()
                    except ValueError:  # a proxy or maintenance page instead of the answer
                        last_error = "the answer is not JSON"
                    if data is not None and not isinstance(data, dict):
                        data, last_error = None, "the answer is not the one expected"
                if data is not None:
                    self.last_retrieved = datetime.now(timezone.utc).isoformat()
                    if cache_path is not None:
                        cache_path.parent.mkdir(parents=True, exist_ok=True)
                        _write_whole(
                            cache_path,
                            json.dumps({"_retrieved": self.last_retrieved, "data": data}),
                        )
                    return data
                if response.status_code == 404 and missing_ok:
                    return None
                if response.status_code != 200:
                    last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                    if response.status_code not in RETRY_STATUS:
                        break
                retry_after = (getattr(response, "headers", None) or {}).get("Retry-After")
                if retry_after and str(retry_after).isdigit():
                    wait = int(retry_after)
                    if wait > LONGEST_WAIT:  # a daily quota is spent
                        break
            if attempt < self.max_retries - 1:
                time.sleep(wait)
        raise self.error_class(f"Request failed ({url}): {last_error}")


def _hide(message: str, private_params: dict[str, Any] | None) -> str:
    """Remove API keys and e-mail addresses from an error message that quotes the URL."""
    for name in private_params or {}:
        message = re.sub(rf"({re.escape(name)}=)[^&\s]+", r"\1***", message)
    return message


def _write_whole(path: Path, text: str) -> None:
    """Write a cached answer in one step, so that an interrupted run never leaves half of it."""
    part = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.part")
    part.write_text(text, encoding="utf-8")
    try:
        part.replace(path)
    except OSError:  # Windows: another thread is reading the same answer, already stored
        part.unlink(missing_ok=True)


def batched(items: list[Any], size: int) -> list[list[Any]]:
    """Split ``items`` into lists of at most ``size`` elements."""
    return [items[i : i + size] for i in range(0, len(items), size)]


def normalize_doi(doi: str | None) -> str | None:
    """Lower-case a DOI and strip ``https://doi.org/`` and ``doi:`` prefixes."""
    if doi is None or doi != doi:  # None or NaN
        return None
    doi = str(doi).strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "doi:"):
        doi = doi.removeprefix(prefix)
    return doi or None
