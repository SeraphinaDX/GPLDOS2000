#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Inventory added app collections without running their installers or scripts.

Tree coverage is path/count/size metadata. Hashes cover top-level files in the
app folders and selected top-level demo support files, not the bulk demo tree.
"""
import collections
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO_HASHES = {"README.TXT", "CWSDPMI.EXE", "dos4gw.exe", "dos32a.exe", "ctmouse.exe"}


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        first = source.read(32)
        digest.update(first)
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return {"path": path.relative_to(ROOT).as_posix(), "size": path.stat().st_size,
            "sha256": digest.hexdigest(), "prefix_hex": first[:16].hex()}


def main():
    output = []
    for folder in sorted((ROOT / "images/apps").iterdir()):
        if not folder.is_dir():
            continue
        counts = collections.Counter()
        total = size = 0
        for directory, _, names in os.walk(folder, followlinks=False):
            for name in names:
                path = Path(directory) / name
                if path.is_symlink():
                    continue
                total += 1
                size += path.stat().st_size
                counts[path.suffix.lower() or "(none)"] += 1
        hashes = [fingerprint(path) for path in sorted(folder.iterdir())
                  if path.is_file() and not path.is_symlink()
                  and (folder.name != "demotest-master" or path.name in DEMO_HASHES)]
        output.append({"collection": folder.name, "files": total, "bytes": size,
                       "extensions": dict(counts.most_common(16)), "top_level_hashes": hashes,
                       "gpldos_execution": "not attempted"})
    print(json.dumps({"scope": __doc__.strip(), "collections": output}, indent=2))


if __name__ == "__main__":
    main()
