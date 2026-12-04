# SPDX-License-Identifier: GPL-3.0-only
"""Original FAT directory fixtures, installed only in disposable test images."""
import struct


def install(disk):
    for name, attr, size in (
        ("QRYA.TST", 0x20, 3), ("QRYB.TST", 0x21, 5),
        ("QRYH.TST", 0x22, 7), ("QRYS.TST", 0x24, 9),
        ("QRYD.TST", 0x10, 0), ("QRYV.TST", 0x08, 0),
        ("QRYX.TST", 0x20, 0), ("QRYL.TST", 0x0f, 0),
    ):
        disk.replace(name, b"x" * size)
        base, ext = name.split(".")
        key = f"{base:8}{ext:3}".encode("ascii")
        for pos in range(19 * 512, 33 * 512, 32):
            if disk.data[pos:pos + 11] == key:
                disk.data[pos + 11] = attr
                struct.pack_into("<HH", disk.data, pos + 22, 0x645c, 0x5822)
                if name == "QRYX.TST":
                    disk.data[pos] = 0xe5
                break
        else:
            raise AssertionError(name)
