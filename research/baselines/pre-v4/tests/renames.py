# SPDX-License-Identifier: GPL-3.0-only
"""Rename/delete API oracle and independent FAT/directory persistence checks."""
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


def verify(data, native=False):
    volume = Volume(data)
    assert volume.mirrors_equal()
    assert volume.read_file("RD2/MOVED.DAT") == b"m" * 5005
    record = volume.lookup("RD2/MOVED.DAT")
    assert record["time"] == 0x645c and record["date"] == 0x5822
    for name in ("RD1/OLD.DAT", "RD1/NEW.DAT", "RD1/TAKEN.DAT", "RD1/DELETE.DAT"):
        try:
            volume.lookup(name)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError(name)
    if native:
        used = sum(volume.get(c) != 0 for c in range(2, volume.clusters + 2))
        assert used == 2 + (5005 + volume.spc * 512 - 1) // (volume.spc * 512)
        assert record["cluster"] == 4, "rename copied data rather than preserving its chain"
    return record


def main():
    source = ROOT / "build/gpldos.img"
    original = source.read_bytes()
    bootsector = (ROOT / "build/boot.bin").read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix="gpldos-rename-") as tmp:
        image = pathlib.Path(tmp) / "c.img"
        for size in (None, 24):
            image.write_bytes(blank(bootsector, size))
            output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
                ("rendel", b"RENDEL PASS\r\n"),
            ), hard_disk=image, hard_disk_readonly=False)
            assert b"FAIL" not in output
            written = image.read_bytes()
            record = verify(written, native=True)
            reboot = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
                ("rendel v", b"RENDEL PASS\r\n"),
            ), hard_disk=image, hard_disk_readonly=False)
            assert b"FAIL" not in reboot and image.read_bytes() == written
            records.append({"bytes": len(written), "metadata": record,
                            "sha256": hashlib.sha256(written).hexdigest(),
                            "console": output.decode("ascii")})
        image.write_bytes(blank(bootsector, 24))
        guard = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("rendel o", b"RENDEL PASS\r\n"),
        ), hard_disk=image, hard_disk_readonly=False)
        assert b"FAIL" not in guard
        volume = Volume(image.read_bytes())
        assert volume.mirrors_equal() and volume.read_file("OPEN.DAT") == b"m" * 5005
        try:
            volume.lookup("CLOSED.DAT")
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("open file was renamed")
        # Same probe, writable disposable PC DOS A:; original source is untouched.
        reference_path = ROOT / "images/pcdos2000/disk01.img"
        reference_bytes = reference_path.read_bytes()
        reference = Fat12(reference_bytes)
        reference.replace("SETUP2.OVL", b"")
        reference.replace("RENDEL.COM", (ROOT / "build/rendel.com").read_bytes())
        reference.replace("AUTOEXEC.BAT", b"@ECHO OFF\r\nRENDEL.COM A\r\n")
        oracle_image = pathlib.Path(tmp) / "pcdos.img"
        oracle_image.write_bytes(reference.data)
        oracle = boot(oracle_image, b"RENDEL PASS\r\n", floppy_writable=True)
        assert b"FAIL" not in oracle
        verify(oracle_image.read_bytes())
        assert reference_path.read_bytes() == reference_bytes
        (ROOT / "build/rename-results.json").write_text(json.dumps({
            "program_sha256": hashlib.sha256((ROOT / "build/rendel.com").read_bytes()).hexdigest(),
            "native": records, "open_file_guards": guard.decode("ascii"),
            "reference_source_sha256": hashlib.sha256(reference_bytes).hexdigest(),
            "reference_console": oracle.decode("ascii"),
        }, indent=2) + "\n")
    assert source.read_bytes() == original
    print("PASS: rename/move metadata and data identity, deletion/reclamation, failures, reboot and PC DOS oracle")


if __name__ == "__main__":
    main()
