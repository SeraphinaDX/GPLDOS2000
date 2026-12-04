# SPDX-License-Identifier: GPL-3.0-only
"""Create an original unpartitioned 24 MiB FAT16 destination volume."""
import argparse
import pathlib
import struct


def blank(boot, size_mib=None):
    if len(boot) != 512 or boot[510:] != b"\x55\xaa":
        raise ValueError("requires original GPLDOS boot sector")
    if size_mib not in (None, 24):
        raise ValueError("supported sizes: 1.44 MB FAT12 or 24 MiB FAT16")
    if size_mib == 24:
        data = bytearray(24 * 1024 * 1024)
        data[:512] = boot
        data[3:11] = b"GPLDOS C"
        data[13] = 4
        struct.pack_into("<H", data, 17, 512)
        struct.pack_into("<H", data, 19, 49152)
        data[21] = 0xf8
        struct.pack_into("<H", data, 22, 48)
        struct.pack_into("<HH", data, 24, 63, 16)
        data[36] = 0x80
        data[54:62] = b"FAT16   "
        for start in (512, 49 * 512):
            data[start:start + 4] = b"\xf8\xff\xff\xff"
        return data
    data = bytearray(1474560)
    data[:512] = boot
    data[512:515] = data[5120:5123] = b"\xf0\xff\xff"
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--size-mib", type=int, choices=(24,), default=24)
    args = parser.parse_args()
    boot = pathlib.Path(__file__).resolve().parents[1] / "build/boot.bin"
    with args.output.open("xb") as target:
        target.write(blank(boot.read_bytes(), args.size_mib))


if __name__ == "__main__":
    main()
