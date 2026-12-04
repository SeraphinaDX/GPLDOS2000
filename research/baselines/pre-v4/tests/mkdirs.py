# SPDX-License-Identifier: GPL-3.0-only
"""Directory persistence and no-mutation failure checks on disposable volumes."""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile
from boot import boot, ROOT
from reference import Fat12
from voldata import Volume
sys.path.insert(0, str(ROOT / "tools"))
from mkvol import blank


def critical_fail_launcher(directory):
    """Run the unchanged rejection probe with an explicit INT24 Fail policy."""
    assembly = '''.intel_syntax noprefix
.code16
.global _start
_start:
mov bx,0x1000
mov ah,0x4a
int 0x21
jc fail
mov dx,offset critical
mov ax,0x2524
int 0x21
mov ax,cs
mov word ptr [params+4],ax
mov dx,offset child
mov bx,offset params
mov ax,0x4b00
int 0x21
jc fail
mov ah,0x4d
int 0x21
test ax,ax
jnz fail
mov si,offset passed
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
fail:
mov ax,0x4c01
int 0x21
critical:
mov al,3
iret
child: .asciz "MKDTEST.COM"
params: .word 0,tail,0,0,0,0,0
tail: .byte 4
.ascii " a r"
.byte 13
passed: .asciz "MKDFAIL WRAPPER PASS"
'''
    (directory / 'fail.s').write_text(assembly)
    subprocess.run(['as', '--32', '-o', str(directory / 'fail.o'), str(directory / 'fail.s')], check=True)
    subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'fail.com'), str(directory / 'fail.o')], check=True)
    return (directory / 'fail.com').read_bytes()


def entry(data, start, end, name):
    base, _, ext = name.partition(".")
    key = f"{base:8}{ext:3}".encode("ascii")
    for pos in range(start, end, 32):
        if data[pos:pos + 11] == key:
            return pos
    raise AssertionError(f"missing directory entry {name}")


def inspect(data):
    disk = Volume(data)
    assert disk.mirrors_equal(), "FAT mirrors diverged"
    root = entry(data, disk.root_start * 512, disk.data_start * 512, "WTROOT")
    assert data[root + 11] == 0x10
    cluster = struct.unpack_from("<H", data, root + 26)[0]
    assert disk.get(cluster) >= (0xff8 if disk.bits == 12 else 0xfff8)
    start = disk.cluster_offset(cluster)
    assert data[start:start + 11] == b".          "
    assert data[start + 32:start + 43] == b"..         "
    assert struct.unpack_from("<H", data, start + 26)[0] == cluster
    assert struct.unpack_from("<H", data, start + 58)[0] == 0
    child = entry(data, start + 64, start + 512, "CHILD")
    assert data[child + 11] == 0x10
    subcluster = struct.unpack_from("<H", data, child + 26)[0]
    assert subcluster != cluster and disk.get(subcluster) >= (0xff8 if disk.bits == 12 else 0xfff8)
    sub = disk.cluster_offset(subcluster)
    assert data[sub:sub + 11] == b".          "
    assert data[sub + 32:sub + 43] == b"..         "
    assert struct.unpack_from("<H", data, sub + 26)[0] == subcluster
    assert struct.unpack_from("<H", data, sub + 58)[0] == cluster
    return {"parent_cluster": cluster, "child_cluster": subcluster}


def main():
    source = ROOT / "build/gpldos.img"
    original = source.read_bytes()
    fresh = bytes(blank((ROOT / "build/boot.bin").read_bytes()))
    with tempfile.TemporaryDirectory(prefix="gpldos-mkdir-") as tmp:
        volume = pathlib.Path(tmp) / "c.img"
        volume.write_bytes(fresh)
        output = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("mkdtest", b"MKDTEST PASS\r\n"),
            ("fileio", b"FILEIO PASS\r\n"),
        ), hard_disk=volume, hard_disk_readonly=False)
        assert b"FAIL" not in output, output
        written = volume.read_bytes()
        native = inspect(written)
        assert written[:512] == fresh[:512]
        disk = Fat12(written)
        allocated = sum(disk.get(n) != 0 for n in range(2, 2849))
        assert allocated == 2, allocated
        reboot = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("mkdtest v", b"MKDTEST PASS\r\n"),
        ), hard_disk=volume, hard_disk_readonly=False)
        assert b"FAIL" not in reboot and volume.read_bytes() == written
        # Explicit failure policy makes the API assertion independent of the
        # default critical-error UI. Keep the original child and assertions.
        guarded = Fat12(original)
        guarded.replace('MKDFAIL.COM', critical_fail_launcher(pathlib.Path(tmp)))
        guarded_image = pathlib.Path(tmp) / 'protected.img'
        guarded_image.write_bytes(guarded.data)
        rejected = boot(guarded_image, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("mkdfail", b"MKDFAIL WRAPPER PASS"),
        ))
        assert b'MKDREJECT PASS\r\n' in rejected and b'MKDTEST FAIL' not in rejected
        assert guarded_image.read_bytes() == guarded.data and source.read_bytes() == original
        full = Fat12(fresh)
        for cluster in range(2, 2849):
            full.put(cluster, 0xfff)
        full.data[5120:9728] = full.data[512:5120]
        volume.write_bytes(full.data)
        output_full = boot(source, b"BOOT OK; INT21 console ready\r\nA> ", (
            ("mkdtest r", b"MKDREJECT PASS\r\n"),
        ), hard_disk=volume, hard_disk_readonly=False)
        assert b"FAIL" not in output_full and volume.read_bytes() == full.data
        # The same API probe runs on an explicitly writable disposable PC DOS A:.
        pcdos_source = ROOT / "images/pcdos2000/disk01.img"
        pcdos_original = pcdos_source.read_bytes()
        reference = Fat12(pcdos_original)
        reference.replace("MKDTEST.COM", (ROOT / "build/mkdtest.com").read_bytes())
        reference.replace("AUTOEXEC.BAT", b"@ECHO OFF\r\nMKDTEST.COM A\r\n")
        image = pathlib.Path(tmp) / "pcdos.img"
        image.write_bytes(reference.data)
        oracle = boot(image, b"MKDTEST PASS\r\n", floppy_writable=True)
        assert b"FAIL" not in oracle
        inspect(image.read_bytes())
        assert pcdos_source.read_bytes() == pcdos_original
        (ROOT / "build/mkdir-results.json").write_text(json.dumps({
            "program_sha256": hashlib.sha256((ROOT / "build/mkdtest.com").read_bytes()).hexdigest(),
            "native_volume_sha256": hashlib.sha256(written).hexdigest(),
            "native_clusters": native,
            "native_console": output.decode("ascii"),
            "reference_source_sha256": hashlib.sha256(pcdos_original).hexdigest(),
            "reference_console": oracle.decode("ascii"),
            "checks": ["FAT mirrors", "dot/parent entries", "reboot persistence", "no leaked clusters",
                       "read-only rejection", "full-disk rejection", "shared PC DOS API probe"],
            "protected_media_policy": "Unchanged MKDTEST rejection child under inherited explicit INT24 Fail; disposable read-only boot copy remains byte-identical",
        }, indent=2) + "\n")
    assert source.read_bytes() == original
    print("PASS: persistent nested directories, cwd/search/extended errors, PC DOS comparison, failure preservation")


if __name__ == "__main__":
    main()
