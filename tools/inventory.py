#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Inventory supplied DOS artifacts without executing or modifying them."""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = ("AUTOEXEC.BAT", "CONFIG.SYS", "COMMAND.COM", "WINA20.386",
              "IBMBIO.COM", "IBMDOS.COM")


def inspect(path):
    data = path.read_bytes()
    record = {
        "path": path.relative_to(ROOT).as_posix(),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "prefix_hex": data[:16].hex(),
    }
    # A signature is evidence of a format candidate, not validated code.
    if data[:2] == b"MZ" and len(data) >= 28:
        h = struct.unpack_from("<14H", data)
        record["mz_header"] = dict(zip(
            ("signature", "last_page_bytes", "pages", "relocations",
             "header_paragraphs", "min_extra_paragraphs", "max_extra_paragraphs",
             "initial_ss", "initial_sp", "checksum", "initial_ip", "initial_cs",
             "relocation_table_offset", "overlay"), h))
    if data[:4] == b"\xff\xff\xff\xff" and len(data) >= 18:
        record["device_header_candidate"] = {
            "attributes": struct.unpack_from("<H", data, 4)[0],
            "strategy_offset": struct.unpack_from("<H", data, 6)[0],
            "interrupt_offset": struct.unpack_from("<H", data, 8)[0],
            "name_or_unit_bytes_hex": data[10:18].hex(),
        }
    marker = data.find(b"PKLITE")
    if marker >= 0:
        record["pklite_marker_offset"] = marker
    return record


def main():
    paths = [ROOT / name for name in ROOT_FILES]
    paths += sorted(p for folder in ("DOS", "images")
                    for p in (ROOT / folder).rglob("*") if p.is_file())
    print(json.dumps({
        "scope": "Six root runtime/configuration files and all files under DOS/ and images/",
        "files": [inspect(p) for p in paths],
    }, indent=2))


if __name__ == "__main__":
    main()
