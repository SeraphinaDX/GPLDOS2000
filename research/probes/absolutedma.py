# SPDX-License-Identifier: GPL-3.0-only
"""Capture full linear/wrapped windows and BIOS pointers at raw-I/O boundaries."""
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
from abstrace import instrument, decode


def source(packet, write, offset, count):
    assembly = program(packet, write, offset, count)
    assembly = assembly.replace('mov ax,cs\nadd ax,0x1000', 'mov ax,0x4000')
    seed = '''mov ax,0x4000
mov es,ax
xor di,di
mov cx,512
mov al,'W'
rep stosb
mov cx,512
mov al,'X'
rep stosb
'''
    assembly = assembly.replace('mov word ptr [saved_sp],sp\n', seed + 'mov word ptr [saved_sp],sp\n', 1)
    assembly = instrument(assembly, drive=1, vector_trace=True)
    dump = ''
    for name, segment in [('linear', 'word ptr [normalized]'), ('wrapped', '0x4000')]:
        dump += f'''mov si,offset {name}_marker
mov cx,8
{name}_prefix:
lodsb
out 0xe9,al
loop {name}_prefix
mov ax,{segment}
mov es,ax
mov si,{offset % 16 if name == 'linear' else 0}
mov cx,1024
{name}_dump:
mov al,byte ptr es:[si]
inc si
out 0xe9,al
loop {name}_dump
'''
    assembly = assembly.replace('mov si,offset result\n', dump + 'mov si,offset result\n', 1)
    assembly += '\nlinear_marker: .ascii "LINEAR!!"\nwrapped_marker: .ascii "WRAPPED!"\n'
    return assembly


def runs(data):
    result = []
    for byte in data:
        if result and result[-1]['byte'] == byte:
            result[-1]['count'] += 1
        else:
            result.append({'byte': byte, 'count': 1})
    return result


def main():
    paths = [arg for arg in sys.argv[1:] if not arg.startswith('--')]
    candidate = pathlib.Path(paths[0]).resolve() if paths else None
    odd = '--odd' in sys.argv
    media = ROOT / ('build/gpldos.img' if candidate else 'images/pcdos2000/disk01.img')
    original = media.read_bytes()
    sha = lambda data: hashlib.sha256(data).hexdigest()
    kernel = sha((candidate / 'build/kernel.bin').read_bytes()) if candidate else 'pcdos'
    out = ROOT / 'build/absolutedma' / (kernel[:12] + '-base4000-vectors' + ('-odd' if odd else ''))
    out.mkdir(parents=True, exist_ok=True)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-absolute-dma-') as temp:
        directory = pathlib.Path(temp)
        for packet in [False, True]:
            for write in [False, True]:
                for offset, count in ([(0xfe00, 2), (0xff00, 1), (0xff01, 1)] if odd else [(0xfe00, 2), (0xff00, 1)]):
                    assembly = source(packet, write, offset, count)
                    tag = f'{packet}-{write}-{offset}'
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
                    assert ax == 0 and not flags & 1 and delta == 0
                    windows = {}
                    for name, marker in [('linear', b'LINEAR!!'), ('wrapped', b'WRAPPED!')]:
                        position = output.index(marker) + 8
                        data = output[position:position+1024]
                        assert len(data) == 1024
                        (out / (tag + '.' + name + '.bin')).write_bytes(data)
                        windows[name] = {'sha256': sha(data), 'runs': runs(data)}
                    after = b.read_bytes()
                    assert after[:-1024] == before[:-1024] and a.read_bytes() == disk.data
                    if not write:
                        assert after == before
                    row = {'packet': packet, 'write': write, 'offset': offset, 'count': count,
                           'ax': ax, 'flags': flags, 'stack_flags': stacked, 'stack_delta': delta,
                           'windows': windows, 'disk_hash': sha(after[-1024:]), 'disk_runs': runs(after[-1024:]),
                           'requests': decode(output), 'probe_sha256': sha(probe)}
                    position = output.index(b'OLD13!') + 6
                    row['original_int13'] = list(struct.unpack('<2H', output[position:position+4]))
                    records.append(row)
                    (out / 'results.json').write_text(json.dumps({'kernel_sha256': kernel, 'records': records,
                        'scope': 'Full1024-byte linear and segment-base windows, final two disk sectors and BIOS entry registers. Distinct seeded windows; separate owned transfer area.'}, indent=2) + '\n')
                    transfers = [r for r in row['requests'] if r['ax']>>8 in [2, 3] and r['cx']>>8 == 79]
                    print(tag, windows['linear']['runs'], windows['wrapped']['runs'], [(hex(r['ax']), hex(r['es']), hex(r['bx'])) for r in transfers], flush=True)
    assert media.read_bytes() == original


if __name__ == '__main__':
    main()
