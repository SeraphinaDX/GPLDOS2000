# SPDX-License-Identifier: GPL-3.0-only
"""Boot the original MBR loader from a disposable CHS IDE disk."""
import hashlib
import json
import pathlib
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
TARGET = '''.intel_syntax noprefix
.code16
.global _start
_start:
cmp dl,0x80
jne fail
mov ax,ds
test ax,ax
jnz fail
cmp si,0x7be
jne fail
cmp byte ptr [si],0x80
jne fail
mov si,offset success
emit:
lodsb
test al,al
jz halt
out 0xe9,al
jmp emit
fail:
mov si,offset failure
jmp emit
halt:
cli
hlt
jmp halt
success: .asciz "MBR BOOT PASS"
failure: .asciz "MBR BOOT FAIL"
.org 510
.word 0xaa55
'''


def main():
    output = ROOT / 'build/mbr-boot-validation'
    output.mkdir(exist_ok=False)
    mbr_path = ROOT / 'build/fdisk-create-prototype-v2/mbr.bin'
    mbr = mbr_path.read_bytes()
    partition = (ROOT / 'build/fdisk-create-clone-pcdos/disk-after-mbr.bin').read_bytes()[446:510]
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-mbr-') as temp:
        work = pathlib.Path(temp)
        (work / 'target.s').write_text(TARGET)
        subprocess.run(['as', '--32', '-o', str(work / 'target.o'), str(work / 'target.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'src/boot.ld'), '-o', str(work / 'target.bin'), str(work / 'target.o')], check=True)
        target = (work / 'target.bin').read_bytes()
        for case in ['active', 'no-active', 'two-active', 'bad-signature']:
            disk = bytearray(50 * 16 * 63 * 512)
            disk[:512] = mbr; disk[446:510] = partition
            disk[63*512:64*512] = target
            expected = b'MBR BOOT PASS'
            if case == 'no-active': disk[446] = 0
            if case == 'two-active': disk[462] = 0x80
            if case == 'bad-signature': disk[64*512-2:64*512] = bytes(2)
            if case != 'active': expected = b'No unique active bootable partition.'
            image = work / 'c.img'; image.write_bytes(disk)
            log = work / 'debug.log'; log.write_bytes(b'')
            command = ['qemu-system-i386', '-machine', 'pc', '-accel', 'tcg', '-m', '16M',
                       '-display', 'none', '-serial', 'none', '-monitor', 'none', '-boot', 'c',
                       '-drive', f'file={image},format=raw,if=ide,index=0',
                       '-global', 'ide-hd.cyls=50', '-global', 'ide-hd.heads=16',
                       '-global', 'ide-hd.secs=63', '-global', 'ide-hd.bios-chs-trans=none',
                       '-debugcon', f'file:{log}']
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                deadline = time.monotonic() + 12
                while expected not in log.read_bytes():
                    assert process.poll() is None and time.monotonic() < deadline, log.read_bytes()
                    time.sleep(0.05)
                console = log.read_bytes()
                assert b'MBR BOOT FAIL' not in console
            finally:
                process.terminate(); process.communicate(timeout=3)
            assert image.read_bytes() == disk
            records.append(dict(case=case, console=console.decode(), disk_unchanged=True, command=command))
    (output / 'target.s').write_text(TARGET)
    (output / 'validation.json').write_text(json.dumps(dict(status='passed',
        mbr_sha256=hashlib.sha256(mbr).hexdigest(), records=records,
        scope='Original CHS MBR load/boot-register contract, missing/duplicate active and bad VBR signature; no EDD/large-disk claim'), indent=2)+'\n')
    print('PASS: 4 MBR boot cases')


if __name__ == '__main__': main()
