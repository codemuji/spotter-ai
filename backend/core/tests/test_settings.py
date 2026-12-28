"""Settings fail-fast tests: SECRET_KEY required when DEBUG is off.

Runs manage.py in subprocesses with controlled env vars so the real
settings module is exercised.
"""

import os
import subprocess
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]


def run_check(**env_overrides):
    env = os.environ.copy()
    env.pop("SECRET_KEY", None)
    env.pop("DEBUG", None)
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


class TestSecretKeyFailFast(unittest.TestCase):
    def test_debug_off_without_key_fails(self):
        result = run_check(DEBUG="False")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", result.stderr + result.stdout)

    def test_debug_off_with_key_passes(self):
        result = run_check(DEBUG="False", SECRET_KEY="ci-test-key")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_debug_on_without_key_uses_ephemeral(self):
        result = run_check(DEBUG="True")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_debug_defaults_off(self):
        # No DEBUG env at all -> production mode -> fails without key.
        result = run_check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
