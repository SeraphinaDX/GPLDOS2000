# SPDX-License-Identifier: GPL-3.0-only
"""Compare BIOS ticks, RTC and DOS time before diagnosing timestamp failures."""
import datetime
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from boot import boot
from reference import Fat12

ASM = '''.intel_syntax noprefix
.code16
.global _start
_start:
xor ah,ah
int 0x1a
mov word ptr [record],cx
mov word ptr [record+2],dx
mov ah,2
int 0x1a
mov word ptr [record+4],cx
mov word ptr [record+6],dx
mov ah,0x2c
int 0x21
mov word ptr [record+8],cx
mov word ptr [record+10],dx
mov si,offset record
mov cx,12
emit:
lodsb
out 0xe9,al
loop emit
mov al,'!'
out 0xe9,al
mov al,'T'
out 0xe9,al
mov ax,0x4c00
int 0x21
record: .space 12
'''


def main():
    candidate, output = map(pathlib.Path, sys.argv[1:3])
    assert not output.exists(), 'Preserve previous evidence'
    rows = []
    with tempfile.TemporaryDirectory(prefix='gpldos-liveclock-') as temporary:
        directory = pathlib.Path(temporary)
        (directory / 'p.s').write_text(ASM)
        subprocess.run(['as', '--32', '-o', str(directory / 'p.o'), str(directory / 'p.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'p.com'), str(directory / 'p.o')], check=True)
        probe = (directory / 'p.com').read_bytes()
        for runtime, source in [('PC DOS', ROOT / 'images/pcdos2000/disk01.img'),
                                ('GPLDOS', candidate / 'build/gpldos.img')]:
            before = source.read_bytes()
            disk = Fat12(before)
            disk.replace('LCLK.COM', probe)
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nLCLK\r\n')
            image = directory / 'disk.img'
            image.write_bytes(disk.data)
            started = datetime.datetime.now(datetime.timezone.utc)
            console = boot(image, b'!T' if runtime == 'PC DOS' else b'A> ',
                           [] if runtime == 'PC DOS' else [('lclk', b'!T')])
            end = console.index(b'!T')
            words = struct.unpack('<6H', console[end - 12:end])
            rows.append({'runtime': runtime, 'host_utc': started.isoformat(),
                         'source_sha256': hashlib.sha256(before).hexdigest(),
                         'words': list(words)})
            assert source.read_bytes() == before
    report = {'rows': rows, 'probe_sha256': hashlib.sha256(probe).hexdigest(),
              'script_sha256': hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
              'word_order': ['BIOS ticks CX', 'BIOS ticks DX', 'RTC BCD CX', 'RTC BCD DX', 'DOS time CX', 'DOS time DX'],
              'environment': 'QEMU pc/TCG16MiB, protected disposable A copy, default RTC; no other disks',
              'scope': 'Clock observation only; no BIOS discrepancy root-cause or clone time-conversion defect claim'}
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
