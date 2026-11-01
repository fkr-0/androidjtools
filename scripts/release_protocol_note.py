#!/usr/bin/env python3
"""Generate version-scoped protocol compatibility evidence from canonical declarations."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECL = re.compile(r'val\s+protocolVersions\s*:\s*List<String>\s*=\s*listOf\(([^)]*)\)')


def compatibility(root):
    contract = json.loads((root / "contracts/sync/v1/protocol.json").read_text())
    version = str(contract["version"])
    versions = contract["protocol_versions"]
    if not versions or version not in versions or any(not isinstance(v, str) or not v.isdecimal() for v in versions):
        raise ValueError("Malformed canonical protocol version declaration")
    models = (root / "app/src/main/java/dev/androidjtools/remote/samplelib/SampleLibModels.kt").read_text()
    match = DECL.search(models)
    if not match:
        raise ValueError("Cannot locate client protocolVersions literal declaration")
    tokens = [x.strip() for x in match.group(1).split(",") if x.strip()]
    if not tokens or any(re.fullmatch(r'"[0-9]+"', x) is None for x in tokens):
        raise ValueError("Expected a nonempty literal version list")
    client = [x[1:-1] for x in tokens]
    if len(set(client)) != len(client) or not set(client) & set(versions):
        raise ValueError("Client versions duplicate or have no mutually supported protocol")
    client = sorted(client, key=int)
    gradle = (root / "app/build.gradle.kts").read_text()
    app_version = re.search(r'^\s*versionName\s*=\s*"([^"]+)"', gradle, re.M)
    if not app_version:
        raise ValueError("Missing app versionName")
    label = f"v{client[0]}" if len(client) == 1 else f"v{client[0]}–v{client[-1]}"
    statement = (
        f"Sync protocol compatibility: contract v{version}; Android client supports {label} "
        "(highest mutually supported version; no silent downgrade)."
    )
    return {
        "schema": "androidjtools.release-protocol-compatibility/v1",
        "app_version": app_version.group(1), "contract_version": version,
        "contract_protocol_versions": versions, "client_protocol_versions": client,
        "mutually_supported_protocol_versions": sorted(set(client) & set(versions), key=int),
        "statement": statement,
    }


def release_section(changelog, version):
    match = re.search(r"^## " + re.escape(version) + r" - [^\n]+$", changelog, re.M)
    if not match:
        raise ValueError(f"No release heading for {version}")
    tail = changelog[match.start():]
    next_section = re.search(r"^## ", tail[match.end() - match.start():], re.M)
    end = match.end() - match.start() + next_section.start() if next_section else len(tail)
    return tail[:end].strip()


def generate(root, check=False):
    note = compatibility(root)
    section = release_section((root / "CHANGELOG.md").read_text(), note["app_version"])
    if check and note["statement"] not in section:
        raise ValueError("Current release CHANGELOG section lacks derived protocol statement")
    return note, section


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--notes-out", type=Path)
    args = parser.parse_args()
    note, section = generate(args.root, check=args.check)
    data = json.dumps(note, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(data)
    else:
        print(data, end="")
    if args.notes_out:
        args.notes_out.parent.mkdir(parents=True, exist_ok=True)
        args.notes_out.write_text(section + "\n")


if __name__ == "__main__":
    main()
