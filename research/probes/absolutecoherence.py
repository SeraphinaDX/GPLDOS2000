# SPDX-License-Identifier: GPL-3.0-only
"""Observe raw disk access interleaved with one independently opened file."""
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
from voldata import Volume


def save(offset):
    return f'pushf\npop word ptr [record+{offset+2}]\nmov word ptr [record+{offset}],ax\n'


def file_read():
    return '''mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset byte_buffer
mov cx,1
mov ah,0x3f
int 0x21
'''


def raw(interrupt):
    return f'''mov ax,1
mov bx,offset sector_buffer
mov cx,1
mov dx,33
stc
int {interrupt}
pushf
pop word ptr [raw_flags]
pop word ptr [stack_flags]
'''


def source(dirty, write, action):
    s = '''.intel_syntax noprefix
.code16
.global _start
_start:
cld
mov dx,offset filename
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
''' + file_read() + '''jc failed
mov al,byte ptr [byte_buffer]
mov byte ptr [record],al
'''
    if dirty:
        s += '''mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset changed
mov cx,1
mov ah,0x40
int 0x21
jc failed
'''
    s += '''push cs
pop es
mov di,offset sector_buffer
mov al,'N'
mov cx,512
rep stosb
''' + raw(0x26 if write else 0x25)
    s += '''mov word ptr [record+2],ax
mov ax,word ptr [raw_flags]
mov word ptr [record+4],ax
mov al,byte ptr [sector_buffer]
mov byte ptr [record+6],al
''' + file_read() + save(8) + '''mov al,byte ptr [byte_buffer]
mov byte ptr [record+12],al
'''
    if action == 'reset':
        s += 'mov ah,0x0d\nint 0x21\n'
    elif action == 'commit':
        s += 'mov bx,word ptr [handle]\nmov ah,0x68\nint 0x21\n'
    else:
        s += 'xor ax,ax\nclc\n'
    s += save(14) + file_read() + save(18) + '''mov al,byte ptr [byte_buffer]
mov byte ptr [record+22],al
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
''' + save(24) + raw(0x25) + '''mov word ptr [record+28],ax
mov ax,word ptr [raw_flags]
mov word ptr [record+30],ax
mov al,byte ptr [sector_buffer]
mov byte ptr [record+32],al
mov si,offset record
mov cx,34
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,10
emit_done:
lodsb
out 0xe9,al
loop emit_done
mov ax,0x4c00
int 0x21
failed:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
filename: .asciz "B:COHER.DAT"
handle: .word 0
changed: .byte 'X'
byte_buffer: .byte 0
raw_flags: .word 0
stack_flags: .word 0
record: .space 34
sector_buffer: .space 512
done: .ascii "COHER DONE"
'''
    return s


def main():
    paths = [arg for arg in sys.argv[1:] if not arg.startswith('--')]
    candidate = pathlib.Path(paths[0]).resolve() if paths else None
    trace = '--trace' in sys.argv
    trace_write = '--trace-write' in sys.argv
    media = ROOT / ('build/gpldos.img' if candidate else 'images/pcdos2000/disk01.img')
    original = media.read_bytes()
    sha = lambda data: hashlib.sha256(data).hexdigest()
    kernel = sha((candidate / 'build/kernel.bin').read_bytes()) if candidate else 'pcdos'
    out = ROOT / 'build/absolutecoherence' / (kernel[:12] + ('-trace-write-v2' if trace and trace_write else '-trace-v2' if trace else ''))
    out.mkdir(parents=True, exist_ok=True)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-absolute-coherence-') as temp:
        directory = pathlib.Path(temp)
        for dirty in [False, True]:
            for write in [False, True]:
                for action in ['none', 'commit', 'reset']:
                    if trace and (not dirty or write != trace_write or action != 'none'):
                        continue
                    assembly = source(dirty, write, action)
                    if trace:
                        from abstrace import instrument
                        assembly = instrument(assembly, drive=1, result_label='record')
                        def phase(value):
                            return 'push ax\n' + ''.join(f'mov al,{byte}\nout 0xe9,al\n' for byte in b'PHASE!' + bytes([value])) + 'pop ax\n'
                        assembly = assembly.replace('mov dx,offset changed\n', phase(11) + 'mov dx,offset changed\n', 1)
                        assembly = assembly.replace('mov ah,0x40\nint 0x21\njc failed\n', 'mov ah,0x40\nint 0x21\njc failed\n' + phase(12), 1)
                        assembly = assembly.replace('mov ax,1\nmov bx,offset sector_buffer\n', phase(20) + 'mov ax,1\nmov bx,offset sector_buffer\n')
                        interrupt = 38 if write else 37
                        assembly = assembly.replace(f'int {interrupt}\n', f'int {interrupt}\n' + phase(21), 1)
                    tag = f'{dirty}-{write}-{action}'
                    (out / (tag + '.s')).write_text(assembly)
                    (directory / 'p.s').write_text(assembly)
                    subprocess.run(['as', '--32', '-o', str(directory / 'p.o'), str(directory / 'p.s')], check=True)
                    subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'p.com'), str(directory / 'p.o')], check=True)
                    probe = (directory / 'p.com').read_bytes()
                    disk = Fat12(original)
                    for name, data in [('COHER.COM', probe), ('CONFIG.SYS', b'BUFFERS=15\r\nFILES=40\r\n'), ('AUTOEXEC.BAT', b'@ECHO OFF\r\nCOHER.COM\r\n')]:
                        disk.replace(name, data)
                    if candidate:
                        disk.replace('KERNEL.SYS', (candidate / 'build/kernel.bin').read_bytes())
                    a, b = directory / 'a.img', directory / 'b.img'
                    a.write_bytes(disk.data)
                    volume = Volume(blank((ROOT / 'build/boot.bin').read_bytes()))
                    volume.add_file('COHER.DAT', b'O' * 512, first_cluster=2)
                    entry = volume.lookup('COHER.DAT')
                    before = bytes(volume.data)
                    b.write_bytes(before)
                    output = boot(a, b'A> ' if candidate else b'COHER DONE', [('coher', b'COHER DONE')] if candidate else (), extra_image=b, extra_floppy_writable=True)
                    (out / (tag + '.debug.bin')).write_bytes(output)
                    stop = output.index(b'COHER DONE')
                    values = struct.unpack('<17H', output[stop-34:stop])
                    for index in [2, 5, 8, 10, 13, 15]:
                        assert not values[index] & 1, (index, values)
                    after = b.read_bytes()
                    masked = bytearray(after)
                    masked[33*512:34*512] = before[33*512:34*512]
                    masked[entry['offset']+22:entry['offset']+26] = before[entry['offset']+22:entry['offset']+26]
                    assert masked == before and a.read_bytes() == disk.data
                    final = Volume(after).read_file('COHER.DAT')
                    assert values[0] == ord('O') and values[16] == final[0]
                    row = {'dirty': dirty, 'raw_write': write, 'action': action,
                           'words': list(values), 'raw_buffer_byte': values[3],
                           'read_after_raw': values[6], 'read_after_action': values[11],
                           'final_byte': values[16], 'file_sha256': sha(final),
                           'probe_sha256': sha(probe)}
                    if trace:
                        from abstrace import decode
                        idle_values, cursor = [], 0
                        while (cursor := output.find(b'ABS_IDLE!', cursor)) >= 0:
                            idle_values.append(output[cursor+9])
                            cursor += 10
                        assert idle_values == [0, 0]
                        row['idle_indos'] = idle_values
                        events, cursor = [], 0
                        while (cursor := output.find(b'BIOS13!', cursor)) >= 0:
                            event = decode(output[cursor:cursor+42])[0]
                            marker = output.rfind(b'PHASE!', 0, cursor)
                            event['phase'] = output[marker+6] if marker >= 0 else 0
                            events.append(event)
                            cursor += 42
                        row['bios_events'] = events
                    records.append(row)
                    (out / 'results.json').write_text(json.dumps({'kernel_sha256': kernel, 'records': records,
                        'scope': 'One-sector open-file/raw-data interleaving; clean/dirty, raw read/write, none/commit/reset; data and directory timestamp are the only allowed changes.'}, indent=2) + '\n')
                    print(dirty, write, action, row['raw_buffer_byte'], row['read_after_raw'], row['read_after_action'], row['final_byte'], flush=True)
    assert media.read_bytes() == original


if __name__ == '__main__':
    main()
