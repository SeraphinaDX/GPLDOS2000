# SPDX-License-Identifier: GPL-3.0-only
"""DPB validation and block-unit selection on disposable standard/invalid media."""
import pathlib
import tempfile
from boot import boot, ROOT


def main():
    source = ROOT / "build/gpldos.img"
    original = source.read_bytes()
    second = bytearray(original)
    second[3:11] = b"GPLDOS B"
    with tempfile.TemporaryDirectory(prefix="gpldos-diskinfo-") as tmp:
        image = pathlib.Path(tmp) / "b.img"
        image.write_bytes(second)
        commands = (("dskquery both", b"DSKQUERY PASS\r\n"),
                    ("fileio", b"FILEIO PASS\r\n"))
        output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ",
                      commands, extra_image=image)
        assert b"FAIL" not in output, output
        second[13] = 2  # mismatched cluster geometry must not return a valid DPB
        image.write_bytes(second)
        commands = (("dskquery absent", b"DSKQUERY PASS\r\n"),
                    ("fileio", b"FILEIO PASS\r\n"))
        output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ",
                      commands, extra_image=image)
        assert b"FAIL" not in output, output
    output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", commands)
    assert b"FAIL" not in output, output
    assert source.read_bytes() == original
    print("PASS: distinct A/B DPBs and raw block units, invalid/absent B media, file I/O recovery")


if __name__ == "__main__":
    main()
