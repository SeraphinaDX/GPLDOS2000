# SPDX-License-Identifier: GPL-3.0-only
"""Run directory searches on a disposable image with original metadata fixtures."""
import pathlib
import tempfile
import argparse
import hashlib
import json
from boot import boot, ROOT
from reference import Fat12
from searchdata import install


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--image',type=pathlib.Path,default=ROOT/'build/gpldos.img')
    parser.add_argument('--output',type=pathlib.Path)
    args=parser.parse_args()
    source = args.image
    original = source.read_bytes()
    disk = Fat12(original)
    probe=(ROOT/'build/findtest.com').read_bytes()
    disk.replace('FINDTEST.COM',probe)
    disk.replace('EMPTY.DAT',b'')
    install(disk)
    with tempfile.TemporaryDirectory(prefix="gpldos-search-") as tmp:
        image = pathlib.Path(tmp) / "search.img"
        image.write_bytes(disk.data)
        output = boot(image, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("findtest", b"FINDTEST PASS\r\n"),
        ))
        assert b"FAIL" not in output, output
    assert source.read_bytes() == original
    if args.output:
        args.output.write_text(json.dumps(dict(status='passed',
            source_sha256=hashlib.sha256(original).hexdigest(),
            probe_sha256=hashlib.sha256(probe).hexdigest(),
            scope='Wildcard/attribute searches, metadata, interleaved DTAs and drive retention',
            console=output.decode(errors='replace')),indent=2)+'\n')
    print("PASS: wildcard/attribute searches, metadata, interleaved DTAs and drive retention")


if __name__ == "__main__":
    main()
