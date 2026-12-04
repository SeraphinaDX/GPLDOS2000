# SPDX-License-Identifier: GPL-3.0-only
"""Observe persistent second-sector faults and optional BIOS partial progress."""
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
from absoluteedges import program
from absoluteerrors import instrument


def source(packet, write, offset, partial):
    assembly = instrument(program(packet, write, offset, 2), 4, True)
    assembly = assembly.replace('fault13:\npushf\n', '''fault13:
pushf
mov word ptr cs:[request],ax
mov word ptr cs:[request+2],cx
mov word ptr cs:[request+4],dx
pusha
push ds
push cs
pop ds
mov si,offset request_marker
mov cx,7
request_prefix:
lodsb
out 0xe9,al
loop request_prefix
mov si,offset request
mov cx,6
request_body:
lodsb
out 0xe9,al
loop request_body
pop ds
popa
''')
    assembly = assembly.replace('matched13:\n', '''matched13:
cmp cl,18
je selected_fault
cmp cl,17
jne chain13
cmp al,2
jb chain13
selected_fault:
''')
    if partial:
        assembly = assembly.replace('inc word ptr cs:[extra]\npopf', '''inc word ptr cs:[extra]
cmp cl,17
jne no_partial
pusha
push ds
push es
mov al,1
pushf
lcall cs:[old13]
pop es
pop ds
popa
no_partial:
popf''')
    buffer_dump = f'''mov si,offset buffer_marker
mov cx,8
dump_prefix:
lodsb
out 0xe9,al
loop dump_prefix
mov es,word ptr [normalized]
mov si,{offset % 16}
mov cx,1024
dump_buffer:
mov al,byte ptr es:[si]
inc si
out 0xe9,al
loop dump_buffer
'''
    assembly = assembly.replace('mov si,offset result\n', buffer_dump + 'mov si,offset result\n', 1)
    assembly += '\nrequest: .space 6\nrequest_marker: .ascii "PART13!"\nbuffer_marker: .ascii "BUF1024!"\n'
    return assembly


def main():
    candidate = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    media = ROOT / ('build/gpldos.img' if candidate else 'images/pcdos2000/disk01.img')
    original = media.read_bytes()
    sha = lambda data: hashlib.sha256(data).hexdigest()
    kernel = sha((candidate / 'build/kernel.bin').read_bytes()) if candidate else 'pcdos'
    out = ROOT / 'build/absolutepartial' / kernel[:12]
    out.mkdir(parents=True, exist_ok=True)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-absolute-partial-') as temp:
        directory = pathlib.Path(temp)
        for packet in [False, True]:
            for write in [False, True]:
                for offset in [0x2000, 0xfe00]:
                    for partial in [False, True]:
                        assembly = source(packet, write, offset, partial)
                        tag = f'{packet}-{write}-{offset}-{partial}'
                        (out / (tag + '.s')).write_text(assembly)
                        (directory / 'p.s').write_text(assembly)
                        subprocess.run(['as', '--32', '-o', str(directory / 'p.o'), str(directory / 'p.s')], check=True)
                        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'p.com'), str(directory / 'p.o')], check=True)
                        probe = (directory / 'p.com').read_bytes()
                        disk = Fat12(original)
                        for name, data in [('EDGE.COM', probe), ('CONFIG.SYS', b'FILES=40\r\n'), ('AUTOEXEC.BAT', b'@ECHO OFF\r\nEDGE.COM\r\n')]:
                            disk.replace(name, data)
                        if candidate:
                            disk.replace('KERNEL.SYS', (candidate / 'build/kernel.bin').read_bytes())
                        a, b = directory / 'a.img', directory / 'b.img'
                        a.write_bytes(disk.data)
                        before = bytearray(blank((ROOT / 'build/boot.bin').read_bytes()))
                        before[-1024:] = b'R' * 512 + b'S' * 512
                        b.write_bytes(before)
                        output = boot(a, b'A> ' if candidate else b'EDGE DONE', [('edge', b'EDGE DONE')] if candidate else (), extra_image=b, extra_floppy_writable=True)
                        (out / (tag + '.debug.bin')).write_bytes(output)
                        stop = output.index(b'EDGE DONE')
                        ax, flags, stacked, delta, first, second = struct.unpack('<4H2B', output[stop-10:stop])
                        position = output.index(b'ERRDATA!')
                        extra = struct.unpack('<13H', output[position+8:position+34])
                        position = output.index(b'BUF1024!')
                        buffer = output[position+8:position+1032]
                        after = b.read_bytes()
                        assert after[:-1024] == before[:-1024] and after[-512:] == before[-512:]
                        assert a.read_bytes() == disk.data and delta == 0 and flags & 1 and ax == 0x0408
                        assert extra[1] == 0 and extra[7] == extra[10] == 2
                        if not write:
                            assert after == before
                        requests, position = [], 0
                        while (position := output.find(b'PART13!', position)) >= 0:
                            requests.append(dict(zip(['ax', 'cx', 'dx'], struct.unpack('<3H', output[position+7:position+13]))))
                            position += 13
                        row = {'packet': packet, 'write': write, 'offset': offset, 'partial_bios_progress': partial,
                               'ax': ax, 'flags': flags, 'stack_flags': stacked, 'stack_delta': delta,
                               'buffer_hashes': [sha(buffer[:512]), sha(buffer[512:])],
                               'disk_hashes': [sha(after[-1024:-512]), sha(after[-512:])],
                               'buffer_bytes': [first, second], 'bios_faults': extra[0], 'critical_calls': extra[1],
                               'extended': list(extra[7:10]), 'before_extended': list(extra[10:13]),
                               'requests': requests, 'probe_sha256': sha(probe)}
                        records.append(row)
                        (out / 'results.json').write_text(json.dumps({'kernel_sha256': kernel, 'records': records,
                            'scope': 'Persistent second-sector error, with/without first-sector completion in a batched BIOS call; Fail handler, seeded error. Only first tested sector may change. Request shapes and partial outcomes are observations.'}, indent=2) + '\n')
                        print(tag, 'PASS', first, second, extra[0], flush=True)
    assert media.read_bytes() == original


if __name__ == '__main__':
    main()
