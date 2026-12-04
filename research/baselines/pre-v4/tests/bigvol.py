# SPDX-License-Identifier: GPL-3.0-only
"""Independent FAT16 capacity, fragmentation, directory-write and reboot checks."""
import hashlib
import json
import pathlib
import sys
import tempfile
from boot import boot, ROOT
from mkdirs import inspect
from voldata import Volume
sys.path.insert(0, str(ROOT / "tools"))
from mkvol import blank


def main():
    source = ROOT / "build/gpldos.img"
    original = source.read_bytes()
    volume = Volume(blank((ROOT / "build/boot.bin").read_bytes(), size_mib=24))
    assert volume.bits == 16 and volume.clusters == 12255
    volume.add_file("FILE.DAT", (ROOT / "build/file.dat").read_bytes())
    assert volume.clusters * volume.spc * 512 > 14000000
    with tempfile.TemporaryDirectory(prefix="gpldos-bigvol-") as tmp:
        image = pathlib.Path(tmp) / "c.img"
        image.write_bytes(volume.data)
        output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("bigread", b"BIGREAD PASS\r\n"),
            ("mkdtest l", b"MKDTEST PASS\r\n"),
            ("bigread", b"BIGREAD PASS\r\n"),
            ("fileio", b"FILEIO PASS\r\n"),
        ), hard_disk=image, hard_disk_readonly=False)
        assert b"FAIL" not in output, output
        written = image.read_bytes()
        layout = inspect(written)
        result = Volume(written)
        assert result.mirrors_equal()
        assert sum(result.get(c) != 0 for c in range(2, result.clusters + 2)) == 37
        assert written[:512] == volume.data[:512]
        for cluster in (layout["parent_cluster"], layout["child_cluster"]):
            # All remaining sectors of newly allocated directory clusters are zero.
            start = result.cluster_offset(cluster)
            assert written[start + 512:start + 2048] == bytes(1536)
        reboot = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("mkdtest l v", b"MKDTEST PASS\r\n"),
            ("bigread", b"BIGREAD PASS\r\n"),
        ), hard_disk=image, hard_disk_readonly=False)
        assert b"FAIL" not in reboot and image.read_bytes() == written
        # Exercise 16-bit allocation entries across the FAT12 0FFFh boundary.
        boundary = Volume(blank((ROOT / "build/boot.bin").read_bytes(), size_mib=24))
        for cluster in range(2, 4095):
            boundary.put(cluster, 0xffff)
        boundary.mirror()
        image.write_bytes(boundary.data)
        boundary_output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("mkdtest l", b"MKDTEST PASS\r\n"),
        ), hard_disk=image, hard_disk_readonly=False)
        assert b"FAIL" not in boundary_output, boundary_output
        assert inspect(image.read_bytes()) == {"parent_cluster": 4095, "child_cluster": 4096}
        # Reject mismatched large-volume geometry before any write.
        invalid = bytearray(boundary.data)
        invalid[13] = 8
        image.write_bytes(invalid)
        rejected = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("bigread", b"BIGREAD FAIL\r\n"),
        ), hard_disk=image, hard_disk_readonly=False)
        assert image.read_bytes() == invalid
        (ROOT / "build/bigvol-results.json").write_text(json.dumps({
            "volume_bytes": len(written), "data_bytes": volume.clusters * volume.spc * 512,
            "fat_bits": volume.bits, "sectors_per_cluster": volume.spc,
            "clusters": volume.clusters, "image_sha256": hashlib.sha256(written).hexdigest(),
            "console": output.decode("ascii"), "reboot_console": reboot.decode("ascii"),
            "boundary_console": boundary_output.decode("ascii"),
            "invalid_geometry_console": rejected.decode("ascii"),
        }, indent=2) + "\n")
    assert source.read_bytes() == original
    print("PASS: 24 MiB FAT16 capacity, fragmented reads, >0FFFh allocation, persistence and invalid geometry")


if __name__ == "__main__":
    main()
