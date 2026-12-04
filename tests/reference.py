# SPDX-License-Identifier: GPL-3.0-only
"""Run original COM probes on a temporary, modified PC DOS disk-1 copy.

Never edits source media. Derived IBM media is temporary, not a GPLDOS release.
"""
import hashlib
import json
import pathlib
import struct
import tempfile

from boot import boot

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Fat12:
    def __init__(self, data):
        self.data = bytearray(data)
        if (len(data) != 1474560 or data[510:512] != b"\x55\xaa"
                or struct.unpack_from("<HBHBHH", data, 11)
                != (512, 1, 1, 2, 224, 2880)):
            raise ValueError("requires standard 1.44 MB FAT12 image")
        if data[512:5120] != data[5120:9728]:
            raise ValueError("source FAT copies differ")

    def get(self, cluster):
        offset = 512 + cluster + cluster // 2
        value = int.from_bytes(self.data[offset:offset + 2], "little")
        return value >> 4 if cluster & 1 else value & 0xFFF

    def put(self, cluster, value):
        offset = 512 + cluster + cluster // 2
        prior = int.from_bytes(self.data[offset:offset + 2], "little")
        updated = ((prior & 15) | (value << 4) if cluster & 1
                   else (prior & 0xF000) | value)
        self.data[offset:offset + 2] = updated.to_bytes(2, "little")

    def read(self, name):
        base, _, ext = name.upper().partition(".")
        key = f"{base:8}{ext:3}".encode("ascii")
        for pos in range(19 * 512, 33 * 512, 32):
            if self.data[pos:pos + 11] != key:
                continue
            size = struct.unpack_from("<I", self.data, pos + 28)[0]
            cluster = struct.unpack_from("<H", self.data, pos + 26)[0]
            result = bytearray()
            seen = set()
            while len(result) < size:
                if cluster in seen or not 2 <= cluster <= 2848:
                    raise ValueError("invalid or cyclic file chain")
                seen.add(cluster)
                start = (cluster + 31) * 512
                result.extend(self.data[start:start + 512])
                cluster = self.get(cluster)
            return bytes(result[:size])
        raise FileNotFoundError(name)

    def replace(self, name, content):
        base, _, ext = name.upper().partition(".")
        assert 0 < len(base) <= 8 and len(ext) <= 3
        key = f"{base:8}{ext:3}".encode("ascii")
        entry = None
        free = None
        for pos in range(19 * 512, 33 * 512, 32):
            if self.data[pos] in (0, 0xE5) and free is None:
                free = pos
            if self.data[pos:pos + 11] == key:
                entry = pos
                break
        if entry is None:
            entry = free
        else:
            cluster = struct.unpack_from("<H", self.data, entry + 26)[0]
            seen = set()
            while 2 <= cluster <= 2848:
                if cluster in seen:
                    raise ValueError("cyclic FAT chain")
                seen.add(cluster)
                following = self.get(cluster)
                self.put(cluster, 0)
                cluster = following
            if seen and cluster < 0xFF8:
                raise ValueError("broken FAT chain")
        if entry is None:
            raise ValueError("root directory full")
        count = (len(content) + 511) // 512
        available = [n for n in range(2, 2849) if self.get(n) == 0][:count]
        if len(available) != count:
            raise ValueError("disk full")
        for i, cluster in enumerate(available):
            self.put(cluster, available[i + 1] if i + 1 < count else 0xFFF)
            start = (cluster + 31) * 512
            part = content[i * 512:(i + 1) * 512]
            self.data[start:start + 512] = part.ljust(512, b"\x00")
        self.data[entry:entry + 32] = bytes(32)
        self.data[entry:entry + 11] = key
        self.data[entry + 11] = 0x20
        struct.pack_into("<H", self.data, entry + 26, available[0] if count else 0)
        struct.pack_into("<I", self.data, entry + 28, len(content))
        self.data[5120:9728] = self.data[512:5120]


def main():
    source = ROOT / "images/pcdos2000/disk01.img"
    original = source.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    disk = Fat12(original)
    # Free an unused setup overlay in this disposable copy for the large fixture.
    disk.replace("SETUP2.OVL", b"")
    disk.replace("SETUP.COM", b"")
    disk.replace("SETUP1.OVL", b"")
    for name in ("mzprobe", "alias"):
        disk.replace(name + ".EXE", (ROOT / f"build/{name}.exe").read_bytes())
    disk.replace("FILE.DAT", (ROOT / "build/file.dat").read_bytes())
    disk.replace("EMPTY.DAT", b"")
    for name in ("probe", "parent", "return", "memory", "fileio", "fhchild", "sysquery", "syschild", "console", "jfttest", "jftchild", "sysvars", "dirquery", "findtest", "memstrat", "dskquery"):
        disk.replace(name + ".COM", (ROOT / f"build/{name}.com").read_bytes())
    from searchdata import install
    install(disk)
    disk.replace("AUTOEXEC.BAT", b"@ECHO OFF\r\nSET PATH=A:\\\r\nPROBE.COM\r\nMEMORY.COM\r\nMEMORY.COM\r\nPARENT.COM\r\nFILEIO.COM\r\nMZPROBE.EXE\r\nALIAS.EXE\r\nSYSQUERY.COM\r\nCONSOLE.COM\r\nJFTTEST.COM\r\nJFTTEST.COM\r\nSYSVARS.COM\r\nDIRQUERY.COM\r\nFINDTEST.COM\r\nMEMSTRAT.COM\r\nDSKQUERY.COM\r\n")
    with tempfile.TemporaryDirectory(prefix="gpldos-reference-") as tmp:
        image = pathlib.Path(tmp) / "pcdos-probes.img"
        image.write_bytes(disk.data)
        output = boot(image, b"DSKQUERY PASS\r\n")
        assert output.count(b"JFTTEST PASS\r\n") == 2, output
        assert output.count(b"FHCHILD PASS\r\n") == 2, output
        assert output.count(b"PROBE PASS\r\n") == 3, output
        assert output.count(b"MEMORY PASS\r\n") == 4, output
        assert b"MZ PASS" in output and b"ALIAS PASS" in output and b"FILEIO PASS" in output, output
        assert b"PARENT PASS" in output and b"FAIL" not in output, output
        (ROOT / "build/reference-results.json").write_text(json.dumps({
            "source": str(source.relative_to(ROOT)),
            "source_sha256": digest,
            "derived_sha256": hashlib.sha256(disk.data).hexdigest(),
            "programs": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in [*(ROOT / f"build/{name}.com" for name in
                                        ("probe", "parent", "memory", "fileio", "fhchild", "sysquery", "syschild", "console", "jfttest", "jftchild", "sysvars", "dirquery", "findtest", "memstrat", "dskquery")),
                                      ROOT / "build/mzprobe.exe", ROOT / "build/alias.exe"]},
            "console": output.decode("ascii"),
        }, indent=2) + "\n")
        print("PASS: same process, memory, file-handle and console probe binaries pass on PC DOS disk 1")
        print(f"Source SHA-256: {digest}")
    assert source.read_bytes() == original, "source image changed"


if __name__ == "__main__":
    main()
