#!/usr/bin/env python3
"""Offline, isolated vendored FastAPI negative HTTP contract check (not Kotlin proof)."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("SAMPLE_LIB_ROOT", "/home/user/code/sample-lab/third_party/sample-lib")).resolve()


def main():
    if not (ROOT / "src/sample_lib/android_sync.py").is_file():
        print("BLOCKED: vendored Sample Lib source unavailable", file=sys.stderr)
        return 3
    python = ROOT / ".venv/bin/python"
    if not python.is_file():
        print("BLOCKED: existing isolated interpreter unavailable; no downloads", file=sys.stderr)
        return 3
    env = os.environ.copy()
    for key in ("PYTHONPATH", "SAMPLE_LIB_DATABASE_PATH", "SAMPLE_LIB_DATA_ROOT",
                "SAMPLE_LIB_OVERTONE_WS_TOKEN", "SAMPLE_LAB_OVERTONE_WS_TOKEN"):
        env.pop(key, None)
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1",
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    print("TEST SUBJECT: existing actual vendored Sample Lib FastAPI (no live socket)", flush=True)
    print("NOT TESTED: Android Kotlin/OkHttp/JUnit implementation", flush=True)
    return subprocess.run([str(python), "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           str(HERE / "test_kotlin_http_error_contract.py"), *sys.argv[1:]],
                          cwd=HERE, env=env, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
