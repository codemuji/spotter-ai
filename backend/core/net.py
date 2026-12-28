"""Throttled JSON-over-HTTP helper with Django cache support.

External providers are called at most ~1 req/sec per host (courtesy
limit) and responses are cached so repeated plan requests stay cheap.
"""

import hashlib
import threading
import time
from urllib.parse import urlsplit

import requests
from django.core.cache import cache

MIN_INTERVAL_SECONDS = 1.1
# Short per-attempt timeout: upstreams that tarpit rate-limited clients
# must fail fast so retries + the stale fallback can engage inside the
# gunicorn worker timeout.
TIMEOUT_SECONDS = 15
MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = (2.0, 5.0)
RETRY_STATUSES = {429, 502, 503, 504}

_lock = threading.Lock()
_last_call = {}


def cache_key_for(raw_key):
    """Stable, memcached-safe cache key (hex only — no spaces or ':')."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


def _throttled_get(url, params, headers):
    """One rate-limited GET; raises requests.RequestException on failure."""
    host = urlsplit(url).netloc
    with _lock:
        elapsed = time.monotonic() - _last_call.get(host, 0.0)
        if elapsed < MIN_INTERVAL_SECONDS:
            time.sleep(MIN_INTERVAL_SECONDS - elapsed)
        _last_call[host] = time.monotonic()

    return requests.get(
        url, params=params, headers=headers, timeout=TIMEOUT_SECONDS
    )


def get_json(url, params=None, headers=None, cache_key=None, cache_ttl=None):
    """GET url, return parsed JSON. Retries 429/5xx with backoff."""
    if cache_key:
        cache_key = cache_key_for(cache_key)
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    response = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            response = _throttled_get(url, params, headers)
        except requests.RequestException:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            time.sleep(
                RETRY_BACKOFF_SECONDS[
                    min(attempt, len(RETRY_BACKOFF_SECONDS) - 1)
                ]
            )
            continue
        if (
            response.status_code in RETRY_STATUSES
            and attempt < MAX_ATTEMPTS - 1
        ):
            delay = RETRY_BACKOFF_SECONDS[
                min(attempt, len(RETRY_BACKOFF_SECONDS) - 1)
            ]
            retry_after = response.headers.get("Retry-After", "")
            if retry_after.replace(".", "", 1).isdigit():
                delay = min(float(retry_after), 15.0)
            time.sleep(delay)
            continue
        break

    response.raise_for_status()
    data = response.json()

    if cache_key:
        cache.set(cache_key, data, cache_ttl)
    return data
