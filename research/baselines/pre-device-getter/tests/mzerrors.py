# SPDX-License-Identifier: GPL-3.0-only
"""Malformed executable rejection and rollback tests on original GPLDOS images."""
import pathlib
import struct
import tempfile

from boot import boot, ROOT
from reference import Fat12


def main():
    original = (ROOT / "build/gpldos.img").read_bytes()
    module = (ROOT / "build/mzprobe.exe").read_bytes()
    cases = (
        ("zero declared pages", 4, 0),
        ("relocation outside module", 512, 0xFFFF),
        ("initial CS outside module", 22, 0x7000),
        ("initial stack outside allocation", 14, 0x7000),
    )
    with tempfile.TemporaryDirectory(prefix="gpldos-mz-") as tmp:
        for label, offset, value in cases:
            damaged = bytearray(module)
            struct.pack_into("<H", damaged, offset, value)
            disk = Fat12(original)
            disk.replace("MZPROBE.EXE", damaged)
            image = pathlib.Path(tmp) / "bad-exe.img"
            image.write_bytes(disk.data)
            output = boot(image, b"BOOT OK; INT21 console ready\r\nA> ", (
                ("loaderr", b"LOADERR PASS\r\n"),
                ("probe", b"PROBE PASS\r\n"),
            ))
            assert b"FAIL" not in output, output
            print(f"PASS: {label}: format error, rollback, and subsequent COM execution")
    assert (ROOT / "build/gpldos.img").read_bytes() == original


if __name__ == "__main__":
    main()
