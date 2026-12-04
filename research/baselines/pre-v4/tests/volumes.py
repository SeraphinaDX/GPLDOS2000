# SPDX-License-Identifier: GPL-3.0-only
"""Two-drive read and FAT-cache correctness on different layouts/content."""
import pathlib
import tempfile
from boot import boot, ROOT
from reference import Fat12


def main():
    original = (ROOT / "build/gpldos.img").read_bytes()
    second = Fat12(original)
    data = (ROOT / "build/file.dat").read_bytes()
    second.replace("FILE.DAT", bytes(byte ^ 255 for byte in data))
    with tempfile.TemporaryDirectory(prefix="gpldos-volumes-") as tmp:
        image = pathlib.Path(tmp) / "drive-b.img"
        image.write_bytes(second.data)
        output = boot(ROOT / "build/gpldos.img", b"BOOT OK; INT21 console ready\r\nA> ", (
            ("voltest", b"VOLTEST PASS\r\n"),
        ), extra_image=image)
        assert b"FAIL" not in output, output
    output = boot(ROOT / "build/gpldos.img", b"BOOT OK; INT21 console ready\r\nA> ", (
        ("voltest missing", b"VOLBAD PASS\r\n"),
    ))
    assert b"FAIL" not in output, output
    assert (ROOT / "build/gpldos.img").read_bytes() == original
    print("PASS: failed-drive selection preserves existing handles on the other drive")
    print("PASS: A/B handle reads across distinct FATs, 64K boundary and default-drive changes")


if __name__ == "__main__":
    main()
