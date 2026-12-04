# SPDX-License-Identifier: GPL-3.0-only
"""Observe volume-access IOCTLs on disposable disks, including state changes."""
import argparse
import hashlib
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
    parser.add_argument('--input', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--image', type=pathlib.Path,
                        default=ROOT / 'images/pcdos2000/disk01.img')
    parser.add_argument('--runtime', choices=['pcdos', 'gpldos'], default='pcdos')
    parser.add_argument('--exercise', action='store_true',
                        help='Also try free-space, FindFirst, and absolute reads after disabling/enabling D:')
    parser.add_argument('--critical-action', choices=['fail', 'ignore', 'retry-once', 'retry-enable'],
                        default='fail')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    # Each request has independent packet sentinels and a captured critical count.
    cases = [(0x0867, d, s, 0xcc) for d in [0, 1, 2, 3, 4, 26]
             for s in [0, 1]]
    for value in [0, 1, 2, 0]:
        cases += [(0x0847, 4, 0, value), (0x0867, 4, 0, 0xcc)]
    if args.exercise:
        for value in [0, 1]:
            cases += [(0x0847, 4, 0, value), (0x3600, 4, 0, 0xcc),
                      (0x4e00, 4, 0, 0xcc), (0x2500, 4, 0, 0xcc),
                      (0x2600, 4, 0, 0xcc),
                      (0x0867, 4, 0, 0xcc)]
    source = '''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical
mov ax,0x2524
int 0x21
'''
    for i, (function, drive, special, value) in enumerate(cases):
        source += f'''mov word ptr [calls],0
mov dword ptr [critical_detail],0
mov word ptr [packet],0xcccc
mov byte ptr [packet+2],{special}
mov byte ptr [packet+3],{value}
mov word ptr [packet+4],0xcccc
'''
        if function == 0x3600:
            source += f'''mov dl,{drive}
mov ah,0x36
stc
int 0x21
'''
        elif function == 0x4e00:
            source += '''mov dx,offset dta
mov ah,0x1a
int 0x21
mov dx,offset path
mov cx,8
mov ah,0x4e
stc
int 0x21
'''
        elif function in [0x2500, 0x2600]:
            source += f'''mov ax,{drive-1}
mov bx,offset read_buffer
mov cx,1
xor dx,dx
stc
int {0x25 if function == 0x2500 else 0x26}
pushf
pop word ptr cs:[read_flags]
add sp,2
push word ptr cs:[read_flags]
popf
'''
        else:
            source += f'''mov ax,0x440d
mov bx,{drive}
mov cx,{function}
mov dx,offset packet+2
stc
int 0x21
'''
        source += f'''
mov word ptr cs:[results+{i*16}],ax
pushf
pop ax
and ax,1
mov word ptr cs:[results+{i*16+2}],ax
push cs
pop ds
mov ax,word ptr [calls]
mov word ptr [results+{i*16+4}],ax
push cs
pop es
mov si,offset packet
mov di,offset results+{i*16+6}
mov cx,6
cld
rep movsb
mov eax,dword ptr [critical_detail]
mov dword ptr [results+{i*16+12}],eax
'''
    source += f'''lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
push cs
pop ds
mov dx,offset filename
xor cx,cx
mov ah,0x3c
int 0x21
jc failed
mov bx,ax
mov dx,offset results
mov cx,{len(cases)*16}
mov ah,0x40
int 0x21
jc failed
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
failed:
mov ax,0x4c01
int 0x21
critical:
mov word ptr cs:[critical_detail],di
mov word ptr cs:[critical_detail+2],ax
inc word ptr cs:[calls]
mov al,3
iret
old24: .space 4
calls: .word 0
critical_detail: .space 4
packet: .space 6
read_flags: .word 0
read_buffer: .space 512
dta: .space 43
path: .asciz "D:\\????????.???"
filename: .asciz "ACCESS.BIN"
marker: .asciz "ACCESS DONE"
results: .space {len(cases)*16}
'''
    if args.critical_action == 'ignore':
        source = source.replace('mov al,3\niret', 'xor al,al\niret')
    elif args.critical_action == 'retry-once':
        source = source.replace('mov al,3\niret', '''cmp word ptr cs:[calls],1
jne critical_fail
mov al,1
iret
critical_fail:
mov al,3
iret''')
    elif args.critical_action == 'retry-enable':
        source = source.replace('mov al,3\niret', '''pushad
push ds
push es
push cs
pop ds
mov dx,offset enable_packet
mov bx,4
mov cx,0x0847
mov ax,0x440d
int 0x21
pop es
pop ds
popad
mov al,1
iret
enable_packet: .byte 0,1''')
    (output / 'probe.s').write_text(source)
    original = args.image.read_bytes()
    hard_before = args.input.read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-volume-access-') as temporary:
        work = pathlib.Path(temporary)
        subprocess.run(['as', '--32', '-o', str(work / 'probe.o'),
                        str(output / 'probe.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'),
                        '-o', str(work / 'probe.com'), str(work / 'probe.o')], check=True)
        probe = (work / 'probe.com').read_bytes()
        (output / 'probe.com').write_bytes(probe)
        disk = Fat12(original)
        disk.replace('ACCESS.COM', probe)
        disk.replace('CONFIG.SYS', b'FILES=40\r\n')
        disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nACCESS.COM\r\n')
        image = work / 'a.img'; image.write_bytes(disk.data)
        hard = work / 'c.img'; hard.write_bytes(hard_before)
        boot(image, b'ACCESS DONE' if args.runtime == 'pcdos' else b'A> ',
             [] if args.runtime == 'pcdos' else [('access', b'ACCESS DONE')],
             floppy_writable=True, hard_disk=hard, hard_disk_readonly=False,
             hard_disk_geometry=(100, 16, 63), startup_timeout=30)
        data = Volume(image.read_bytes()).read_file('ACCESS.BIN')
        assert len(data) == len(cases)*16
        assert hard.read_bytes() == hard_before
        assert args.image.read_bytes() == original
    (output / 'results.bin').write_bytes(data)
    records = []
    for i, case in enumerate(cases):
        r = data[i*16:(i+1)*16]
        assert r[6:8] == r[10:12] == b'\xcc\xcc'
        records.append(dict(function=hex(case[0]), drive=case[1], special=case[2],
                            input_access=case[3], ax_cf_critical=struct.unpack('<3H', r[:6]),
                            packet=r[8:10].hex(), critical_di_ax=struct.unpack('<2H', r[12:16])))
    report = dict(status='observed', critical_action=args.critical_action,
                  source_image_sha256=hashlib.sha256(original).hexdigest(),
                  hard_input_sha256=hashlib.sha256(hard_before).hexdigest(),
                  probe_sha256=hashlib.sha256(probe).hexdigest(),
                  hard_disk_unchanged=True, records=records)
    (output / 'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(records), flush=True)


if __name__ == '__main__':
    main()
