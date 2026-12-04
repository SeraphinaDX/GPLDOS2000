# SPDX-License-Identifier: GPL-3.0-only
"""Compare DOS sector/DPB/volume-label views of the constructed logical volume."""
import hashlib
import argparse
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests')]
from reference import Fat12
from voldata import Volume
from boot import boot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=pathlib.Path, default=ROOT / 'build/fdisk-logical-labelled.img')
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'build/logical-label-dos-view')
    parser.add_argument('--runtime', choices=['both','pcdos','gpldos'], default='both')
    parser.add_argument('--candidate-image', type=pathlib.Path, default=ROOT / 'build/gpldos.img')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    source = '.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for index, (drive, sector) in enumerate([(2, 0), (2, 97), (3, 0), (3, 97)]):
        offset = index * 516
        source += f'''push cs
pop es
mov di,offset results+{offset+4}
mov cx,512
mov al,0xcc
rep stosb
mov ax,{drive}
mov bx,offset results+{offset+4}
mov cx,1
mov dx,{sector}
int 0x25
pushf
pop cx
add sp,2
push cs
pop ds
mov word ptr [results+{offset}],ax
and cx,1
mov word ptr [results+{offset+2}],cx
'''
    for index, letter in enumerate(['C', 'D']):
        offset = 2064 + index * 96
        source += f'''mov ax,0x3200
mov dl,{index+3}
int 0x21
mov byte ptr cs:[results+{offset}],al
cmp al,0xff
je dpb_done_{index}
mov si,bx
push cs
pop es
mov di,offset results+{offset+1}
mov cx,45
rep movsb
dpb_done_{index}:
push cs
pop ds
mov dx,offset results+{offset+50}
mov ah,0x1a
int 0x21
mov dx,offset path{index}
mov cx,8
mov ah,0x4e
int 0x21
mov word ptr [results+{offset+46}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{offset+48}],ax
'''
    source += '''mov dx,offset filename
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset results
mov cx,2256
mov ah,0x40
int 0x21
jc fail
mov ah,0x3e
int 0x21
mov si,offset marker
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
filename: .asciz "VIEW.BIN"
path0: .asciz "C:\\*.*"
path1: .asciz "D:\\*.*"
marker: .asciz "LABEL VIEW DONE"
results: .space 2256
'''
    (output / 'probe.s').write_text(source)
    before = args.input.read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-label-view-') as temporary:
        work = pathlib.Path(temporary)
        (work / 'probe.s').write_text(source)
        subprocess.run(['as', '--32', '-o', str(work / 'probe.o'), str(work / 'probe.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / 'probe.com'), str(work / 'probe.o')], check=True)
        for runtime, path in [('pcdos', ROOT / 'images/pcdos2000/disk01.img'), ('gpldos', args.candidate_image)]:
            if args.runtime != 'both' and args.runtime != runtime: continue
            original = path.read_bytes(); disk = Fat12(original)
            disk.replace('VIEW.COM', (work / 'probe.com').read_bytes())
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nVIEW.COM\r\n')
            image = work / 'a.img'; image.write_bytes(disk.data)
            hard = work / 'c.img'; hard.write_bytes(before)
            boot(image, b'LABEL VIEW DONE' if runtime == 'pcdos' else b'A> ',
                 [] if runtime == 'pcdos' else [('view', b'LABEL VIEW DONE')],
                 floppy_writable=True, hard_disk=hard, hard_disk_readonly=False,
                 hard_disk_geometry=(100, 16, 63), startup_timeout=30)
            data = Volume(image.read_bytes()).read_file('VIEW.BIN')
            (output / (runtime + '.bin')).write_bytes(data)
            sectors = [dict(drive=drive, sector=sector,
                            ax_cf=struct.unpack_from('<HH', data, i*516),
                            payload_sha256=hashlib.sha256(data[i*516+4:(i+1)*516]).hexdigest())
                       for i, (drive, sector) in enumerate([(2,0),(2,97),(3,0),(3,97)])]
            apis = []
            for i, letter in enumerate(['C', 'D']):
                offset = 2064 + i*96
                apis.append(dict(drive=letter, dpb_status=data[offset], dpb=data[offset+1:offset+46].hex(),
                                 find_ax_cf=struct.unpack_from('<HH',data,offset+46),
                                 dta=data[offset+50:offset+93].hex()))
            assert hard.read_bytes() == before and path.read_bytes() == original
            records.append(dict(runtime=runtime, sectors=sectors, apis=apis))
    (output / 'manifest.json').write_text(json.dumps(dict(status='observed', input_sha256=hashlib.sha256(before).hexdigest(), records=records),indent=2)+'\n')
    print(json.dumps(records))


if __name__ == '__main__': main()
