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
TIMEOUT_SECONDS = 30

_lock = threading.Lock()
_last_call = {}


def cache_key_for(raw_key):
    """Stable, memcached-safe cache key (hex only — no spaces or ':')."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


def get_json(url, params=None, headers=None, cache_key=None, cache_ttl=None):
    """GET url, return parsed JSON. Raises requests.HTTPError on failure."""
    if cache_key:
        cache_key = cache_key_for(cache_key)
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    host = urlsplit(url).netloc
    with _lock:
        elapsed = time.monotonic() - _last_call.get(host, 0.0)
        if elapsed < MIN_INTERVAL_SECONDS:
            time.sleep(MIN_INTERVAL_SECONDS - elapsed)
        _last_call[host] = time.monotonic()

    response = requests.get(
        url, params=params, headers=headers, timeout=TIMEOUT_SECONDS
    )
    response.raise_for_status()
    data = response.json()

    if cache_key:
        cache.set(cache_key, data, cache_ttl)
    return data
