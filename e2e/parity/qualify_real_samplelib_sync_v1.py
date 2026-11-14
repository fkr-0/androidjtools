#!/usr/bin/env python3
"""Run real vendored Sample Lib sync-v1 tests without network or user-service access.

The vendored source is explicitly selected; no standalone Sample Lib fallback is allowed.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
VENDORED = Path("/home/user/code/sample-lab/third_party/sample-lib")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendored-root", type=Path, default=VENDORED)
    parser.add_argument("--pytest-args", nargs=argparse.REMAINDER, default=[])
    args = parser.parse_args()
    root = args.vendored_root.resolve()
    module = root / "src" / "sample_lib" / "android_sync.py"
    if not module.is_file() or not (root / "tests" / "test_android_sync_api.py").is_file():
        parser.error("required actual Sample Lab vendored Sample Lib source/tests missing")
    interpreter = root / ".venv" / "bin" / "python"
    if not interpreter.is_file():
        parser.error("vendored isolated Python environment missing: do not install dependencies automatically")
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment.pop("SAMPLE_LIB_DATABASE_PATH", None)
    environment.pop("SAMPLE_LIB_DATA_ROOT", None)
    environment.pop("SAMPLE_LIB_OVERTONE_WS_TOKEN", None)
    environment.pop("SAMPLE_LAB_OVERTONE_WS_TOKEN", None)
    environment["PYTHONPATH"] = str(root / "src")
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    command = [
        str(interpreter), "-m", "pytest", "-q", "-p", "no:cacheprovider",
        str(HERE / "test_real_samplelib_sync_v1.py"), *args.pytest_args,
    ]
    print("SOURCE: actual Sample Lab vendored Sample Lib", flush=True)
    print("SOURCE_PATH:", module, flush=True)
    return subprocess.run(command, env=environment, cwd=HERE, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
