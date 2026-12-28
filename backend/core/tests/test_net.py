"""Tests for throttled HTTP helper: retries, backoff, cache keys."""

import unittest
from unittest import mock

import requests

from core.net import MAX_ATTEMPTS, cache_key_for, get_json


def _response(status, payload=None, headers=None):
    resp = mock.Mock()
    resp.status_code = status
    resp.headers = headers or {}
    resp.json.return_value = payload if payload is not None else {"ok": True}
    if status >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(
            f"{status} error for url: https://example.com/secret"
        )
    return resp


class TestCacheKeyFor(unittest.TestCase):
    def test_hex_and_deterministic(self):
        k1 = cache_key_for("geocode:Chicago, IL")
        k2 = cache_key_for("geocode:Chicago, IL")
        self.assertEqual(k1, k2)
        self.assertRegex(k1, r"^[0-9a-f]{64}$")

    def test_distinct_inputs(self):
        self.assertNotEqual(
            cache_key_for("a"), cache_key_for("b")
        )


class TestGetJsonRetry(unittest.TestCase):
    def setUp(self):
        # Skip real sleeps and the courtesy throttle delay.
        self._sleep = mock.patch("core.net.time.sleep").start()
        self.addCleanup(mock.patch.stopall)

    def test_success_first_try(self):
        with mock.patch(
            "core.net.requests.get", return_value=_response(200)
        ) as get:
            data = get_json("https://example.com/x")
        self.assertEqual(data, {"ok": True})
        self.assertEqual(get.call_count, 1)

    def test_retries_on_429_then_succeeds(self):
        responses = [_response(429), _response(200, {"ok": 2})]
        with mock.patch(
            "core.net.requests.get", side_effect=responses
        ) as get:
            data = get_json("https://example.com/x")
        self.assertEqual(data, {"ok": 2})
        self.assertEqual(get.call_count, 2)

    def test_gives_up_after_max_attempts(self):
        with mock.patch(
            "core.net.requests.get",
            return_value=_response(429),
        ) as get:
            with self.assertRaises(requests.HTTPError):
                get_json("https://example.com/x")
        self.assertEqual(get.call_count, MAX_ATTEMPTS)

    def test_retries_on_connection_error(self):
        responses = [
            requests.ConnectionError("boom"),
            _response(200, {"ok": 3}),
        ]
        with mock.patch(
            "core.net.requests.get", side_effect=responses
        ) as get:
            data = get_json("https://example.com/x")
        self.assertEqual(data, {"ok": 3})
        self.assertEqual(get.call_count, 2)

    def test_no_retry_on_400(self):
        with mock.patch(
            "core.net.requests.get", return_value=_response(400)
        ) as get:
            with self.assertRaises(requests.HTTPError):
                get_json("https://example.com/x")
        self.assertEqual(get.call_count, 1)

    def test_retry_after_header_capped(self):
        resp = _response(429, headers={"Retry-After": "999"})
        with mock.patch(
            "core.net.requests.get",
            side_effect=[resp, _response(200)],
        ):
            get_json("https://example.com/x")
        # sleep called for backoff; delay must be capped at 15s
        delays = [c.args[0] for c in self._sleep.call_args_list]
        self.assertTrue(all(d <= 15.0 for d in delays))


if __name__ == "__main__":
    unittest.main()
