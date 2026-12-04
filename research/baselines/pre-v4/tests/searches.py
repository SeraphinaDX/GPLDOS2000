# SPDX-License-Identifier: GPL-3.0-only
"""Run directory searches on a disposable image with original metadata fixtures."""
import pathlib
import tempfile
from boot import boot, ROOT
from reference import Fat12
from searchdata import install


def main():
    source = ROOT / "build/gpldos.img"
    original = source.read_bytes()
    disk = Fat12(original)
    install(disk)
    with tempfile.TemporaryDirectory(prefix="gpldos-search-") as tmp:
        image = pathlib.Path(tmp) / "search.img"
        image.write_bytes(disk.data)
        output = boot(image, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("findtest", b"FINDTEST PASS\r\n"),
        ))
        assert b"FAIL" not in output, output
    assert source.read_bytes() == original
    print("PASS: wildcard/attribute searches, metadata, interleaved DTAs and drive retention")


if __name__ == "__main__":
    main()
