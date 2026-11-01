#!/usr/bin/env python3
"""Compare independently built APK byte hashes and ZIP entry metadata."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

NAMES = ("app-debug.apk", "app-release.apk")


def manifest(path):
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt APK")
        return [(x.filename, x.date_time, x.compress_type, x.external_attr, x.flag_bits) for x in archive.infolist()]


def verify(first, second):
    variants = {}
    for name in NAMES:
        a, b = first / name, second / name
        if not a.is_file() or not b.is_file():
            raise ValueError("Missing assembled APK: " + name)
        if manifest(a) != manifest(b):
            raise ValueError(name + ": ZIP entry order/timestamps/metadata differ")
        ah, bh = hashlib.sha256(a.read_bytes()).hexdigest(), hashlib.sha256(b.read_bytes()).hexdigest()
        if ah != bh:
            with zipfile.ZipFile(a) as left, zipfile.ZipFile(b) as right:
                left_hashes = {x.filename: hashlib.sha256(left.read(x.filename)).hexdigest() for x in left.infolist()}
                right_hashes = {x.filename: hashlib.sha256(right.read(x.filename)).hexdigest() for x in right.infolist()}
            differing = sorted(name for name in left_hashes.keys() | right_hashes.keys()
                               if left_hashes.get(name) != right_hashes.get(name))
            detail = ("different member contents: " + ", ".join(differing)) if differing else (
                "ZIP member contents match; discrepancy is in the signing block or APK envelope"
            )
            raise ValueError(name + ": SHA-256 differs: " + ah + " != " + bh + " (" + detail + ")")
        variants[name] = {"sha256": ah, "bytes": a.stat().st_size}
    return {"schema": "androidjtools.reproducible-apks/v1", "variants": variants}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("first", type=Path)
    p.add_argument("second", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    text = json.dumps(verify(args.first, args.second), indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text)
    print(text, end="")
