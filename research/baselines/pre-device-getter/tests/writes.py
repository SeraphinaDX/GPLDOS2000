# SPDX-License-Identifier: GPL-3.0-only
"""Persistent file writes/truncation and identical original DOS API oracle probes."""
import hashlib
import json
import pathlib
import sys
import tempfile
from boot import boot, ROOT
from reference import Fat12
from voldata import Volume
sys.path.insert(0, str(ROOT / "tools"))
from mkvol import blank


def pattern(n):
    return bytes(((i >> 8) ^ (i * 37)) & 255 for i in range(n))


def check(data, native=True):
    volume = Volume(data)
    assert volume.mirrors_equal()
    result = volume.read_file("WRITE.DAT")
    expected = bytearray(pattern(3001))
    expected[510:515] = b"hello"
    assert result[:3001] == expected and result[5000:] == b"hello" and len(result) == 5005
    if native:
        assert result[3001:5000] == bytes(1999)
    assert volume.read_file("ZERO.DAT") == b"" and volume.lookup("ZERO.DAT")["cluster"] == 0
    assert volume.lookup("WRITE.DAT")["time"] == 0x645c
    assert volume.lookup("WRITE.DAT")["date"] == 0x5822
    if native:
        allocated = sum(volume.get(c) != 0 for c in range(2, volume.clusters + 2))
        assert allocated == (5005 + volume.spc * 512 - 1) // (volume.spc * 512), allocated
    return hashlib.sha256(result).hexdigest()


def main():
    source = ROOT / "build/gpldos.img"
    original = source.read_bytes()
    bootsector = (ROOT / "build/boot.bin").read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix="gpldos-writes-") as tmp:
        image = pathlib.Path(tmp) / "c.img"
        for size in (None, 24):
            image.write_bytes(blank(bootsector, size))
            output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
                ("wrttest", b"WRTTEST PASS\r\n"),
                ("fileio", b"FILEIO PASS\r\n"),
            ), hard_disk=image, hard_disk_readonly=False)
            assert b"FAIL" not in output
            written = image.read_bytes()
            digest = check(written)
            reboot = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
                ("wrttest v", b"WRTTEST PASS\r\n"),
            ), hard_disk=image, hard_disk_readonly=False)
            assert b"FAIL" not in reboot and image.read_bytes() == written
            records.append({"volume_bytes": len(written), "content_sha256": digest,
                            "console": output.decode("ascii")})
        # One remaining free cluster: DOS reports partial writes with carry clear.
        full = Volume(blank(bootsector, 24))
        for cluster in range(2, full.clusters + 2):
            full.put(cluster, 0xffff)
        full.put(4096, 0)
        full.mirror()
        image.write_bytes(full.data)
        output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("wrtfail", b"WRTFAIL PASS\r\n"),
        ), hard_disk=image, hard_disk_readonly=False)
        partial = Volume(image.read_bytes())
        assert partial.mirrors_equal() and partial.read_file("PART.DAT") == b"Z" * 2048
        keep = Volume(blank(bootsector, 24))
        keep.add_file("KEEP.DAT", b"preserve me")
        image.write_bytes(keep.data)
        output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("wrtfail h", b"WRTFAIL PASS\r\n"),
        ), hard_disk=image, hard_disk_readonly=False)
        assert image.read_bytes() == keep.data
        # Exact same binaries on a temporary writable PC DOS A: copy.
        pcdos = ROOT / "images/pcdos2000/disk01.img"
        reference_original = pcdos.read_bytes()
        ref = Fat12(reference_original)
        ref.replace("SETUP2.OVL", b"")  # room for the independent 72 KiB write fixture
        ref.replace("WRTTEST.COM", (ROOT / "build/wrttest.com").read_bytes())
        ref.replace("WRTFAIL.COM", (ROOT / "build/wrtfail.com").read_bytes())
        ref.replace("AUTOEXEC.BAT", b"@ECHO OFF\r\nWRTTEST.COM A\r\n")
        refimage = pathlib.Path(tmp) / "pcdos.img"
        refimage.write_bytes(ref.data)
        oracle = boot(refimage, b"WRTTEST PASS\r\n", floppy_writable=True)
        assert b"FAIL" not in oracle
        check(refimage.read_bytes(), native=False)
        ref = Fat12(reference_original)
        ref.replace("WRTFAIL.COM", (ROOT / "build/wrtfail.com").read_bytes())
        ref.replace("AUTOEXEC.BAT", b"@ECHO OFF\r\nWRTFAIL.COM A\r\n")
        free = [c for c in range(2, 2849) if ref.get(c) == 0]
        assert free
        for cluster in free[1:]:
            ref.put(cluster, 0xfff)
        ref.data[5120:9728] = ref.data[512:5120]
        refimage.write_bytes(ref.data)
        partial_oracle = boot(refimage, b"WRTFAIL PASS\r\n", floppy_writable=True)
        assert b"WRTFAIL FAIL" not in partial_oracle
        assert Volume(refimage.read_bytes()).read_file("PART.DAT") == b"Z" * 512
        assert pcdos.read_bytes() == reference_original
        (ROOT / "build/write-results.json").write_text(json.dumps({
            "programs": {name: hashlib.sha256((ROOT / "build" / name).read_bytes()).hexdigest()
                         for name in ("wrttest.com", "wrtfail.com")},
            "native": records, "reference_console": oracle.decode("ascii"),
            "partial_reference_console": partial_oracle.decode("ascii"),
            "reference_source_sha256": hashlib.sha256(reference_original).hexdigest(),
        }, indent=2) + "\n")
    assert source.read_bytes() == original
    print("PASS: persistent FAT12/16 writes, truncation/extension, aliases, attributes/time, full disk and PC DOS oracle")


if __name__ == "__main__":
    main()
