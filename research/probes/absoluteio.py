# SPDX-License-Identifier: GPL-3.0-only
"""Measure absolute disk ABI with independent probes and disposable B: media."""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
from reference import Fat12
from boot import boot
from mkvol import blank


def source():
    prefix = '''.intel_syntax noprefix
.code16
.global _start
_start:
cld
mov ax,cs
mov word ptr [packet+8],ax
mov dl,2
mov ah,0x32
int 0x21
push cs
pop ds
'''
    cases = [('packet-read', 0x25, True, 1, 2879),
             ('classic-read', 0x25, False, 1, 2879),
             ('packet-write', 0x26, True, 1, 2879),
             ('classic-write', 0x26, False, 1, 2879),
             ('invalid-drive', 0x25, True, 255, 2879),
             ('high-sector', 0x25, True, 1, 0xffffffff)]
    for index, (name, interrupt, packet, drive, sector) in enumerate(cases):
        prefix += f'''mov dword ptr [packet],{sector}
mov byte ptr [buffer],{0x5a if index == 2 else 0x4b if index == 3 else 0}
mov word ptr [saved_sp],sp
mov ax,{drive}
mov bx,offset {'packet' if packet else 'buffer'}
mov cx,{65535 if packet else 1}
mov dx,{0x1234 if packet else sector}
mov si,0x2345
mov di,0x3456
stc
int {interrupt}
pushf
pop word ptr [record+14]
mov word ptr [record],ax
mov word ptr [record+2],bx
mov word ptr [record+4],cx
mov word ptr [record+6],dx
mov word ptr [record+8],si
mov word ptr [record+10],di
mov word ptr [record+12],ds
pop word ptr [record+16]
mov ax,sp
sub ax,word ptr [saved_sp]
mov word ptr [record+18],ax
mov al,byte ptr [buffer]
mov byte ptr [record+20],al
mov al,{index}
out 0xe9,al
mov si,offset record
mov cx,22
emit{index}:
lodsb
out 0xe9,al
loop emit{index}
'''
    prefix += '''mov si,offset done
mov cx,8
emit_done:
lodsb
out 0xe9,al
loop emit_done
mov ax,0x4c00
int 0x21
packet: .long 2879
.word 1,buffer,0
saved_sp: .word 0
record: .space 22
buffer: .space 512
done: .ascii "ABS DONE"
'''
    return prefix, cases


def main():
    original = (ROOT / 'images/pcdos2000/disk01.img').read_bytes()
    candidate = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    boot_source = (ROOT / 'build/gpldos.img').read_bytes() if candidate else original
    asm, cases = source()
    with tempfile.TemporaryDirectory(prefix='gpldos-absolute-') as temp:
        directory = pathlib.Path(temp)
        (directory / 'probe.s').write_text(asm)
        subprocess.run(['as', '--32', '-o', str(directory / 'probe.o'), str(directory / 'probe.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'probe.com'), str(directory / 'probe.o')], check=True)
        program = (directory / 'probe.com').read_bytes()
        disk = Fat12(boot_source)
        if candidate:
            disk.replace('KERNEL.SYS', (candidate / 'build/kernel.bin').read_bytes())
        disk.replace('ABS.COM', program)
        disk.replace('CONFIG.SYS', b'FILES=40\r\n')
        disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nABS.COM\r\n')
        a, b = directory / 'a.img', directory / 'b.img'
        a.write_bytes(disk.data)
        target = bytearray(blank((ROOT / 'build/boot.bin').read_bytes()))
        target[-512:] = b'R' * 512
        b.write_bytes(target)
        output = boot(a, b'A> ' if candidate else b'ABS DONE',
                      [('abs', b'ABS DONE')] if candidate else (),
                      extra_image=b, extra_floppy_writable=True)
        stop = output.index(b'ABS DONE')
        raw = output[stop - len(cases) * 23:stop]
        records = []
        for index, (name, *_) in enumerate(cases):
            row = raw[index * 23:(index + 1) * 23]
            assert row[0] == index, output
            values = struct.unpack('<11H', row[1:])
            record = dict(zip(['ax', 'bx', 'cx', 'dx', 'si', 'di', 'ds', 'flags', 'stack_flags', 'stack_delta', 'buffer_byte'], values))
            records.append({'case': name, **record})
            assert record['stack_delta'] == 0
            assert record['si'] == 0x2345 and record['di'] == 0x3456
        expected = bytearray(target)
        expected[-512] = 0x4b
        actual = b.read_bytes()
        if actual != expected:
            evidence = {'records': records, 'changed_offsets': [i for i, (x, y) in enumerate(zip(actual, target)) if x != y][:80],
                        'last_sector_hex': actual[-512:].hex(), 'console_hex': output.hex()}
            (ROOT / 'build/absoluteio-investigation.json').write_text(json.dumps(evidence, indent=2) + '\n')
            raise AssertionError(evidence)
        assert a.read_bytes() == disk.data
        for row in records[:4]:
            assert not row['flags'] & 1, row
            assert row['stack_flags'] & 1, row
            assert row['flags'] ^ row['stack_flags'] == 1, row
        for row in records[4:]:
            assert row['flags'] & 1, row
        assert records[-1]['ax'] == 0x0408
        assert records[0]['buffer_byte'] == records[1]['buffer_byte'] == ord('R')
        result = {'source_sha256': hashlib.sha256(original).hexdigest(),
                  'probe_sha256': hashlib.sha256(program).hexdigest(), 'records': records,
                  'target_before_sha256': hashlib.sha256(target).hexdigest(),
                  'target_after_sha256': hashlib.sha256(expected).hexdigest(),
                  'environment': 'QEMU PC/AT TCG16MiB; ' + ('GPLDOS candidate' if candidate else 'PC DOS') + ' A: read-only; disposable1.44MiB B: writable',
                  'scope': 'Classic/packet single-sector reads/writes, invalid drive, high-LBA rejection, register and extra-flags stack observations. No cache coherence or critical-error injection.'}
        result['kernel_sha256'] = hashlib.sha256((candidate / 'build/kernel.bin').read_bytes()).hexdigest() if candidate else None
        if candidate:
            (ROOT / ('build/absoluteio-' + result['kernel_sha256'][:12] + '.json')).write_text(json.dumps(result, indent=2) + '\n')
        (ROOT / ('build/absoluteio-candidate.json' if candidate else 'build/absoluteio-reference.json')).write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(records, indent=2))
    assert (ROOT / 'images/pcdos2000/disk01.img').read_bytes() == original


if __name__ == '__main__':
    main()
