# SPDX-License-Identifier: GPL-3.0-only
"""Batch native filename-parser observations for punctuation and drive prefixes."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests')]
from boot import boot
from reference import Fat12
from voldata import Volume


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', type=pathlib.Path, required=True)
    parser.add_argument('--runtime', choices=['pcdos', 'gpldos'], required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(exist_ok=False)
    cases = ['', 'D:', 'd:good.txt', 'Z:BAD.TXT', '1:BAD.TXT', '@:BAD.TXT',
             '[:BAD.TXT', '!:BAD.TXT', '"alpha.txt"', 'foo"bar.txt', 'foo.txt"',
             'foo>bar', 'foo<bar', 'foo|bar', 'foo=bar', 'foo+bar', 'foo,bar',
             'foo;bar', 'foo[bar', 'foo]bar', 'foo/bar', r'foo\bar', 'foo:bar',
             r'C:\DIR\FILE.TXT', '/Q', ' ,one.txt;two.bin', '\nalpha.txt']
    source = '.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    for i, text in enumerate(cases):
        source += f'''push cs
pop ds
push cs
pop es
mov di,offset buffer
mov al,0xcc
mov cx,32
cld
rep stosb
mov si,offset input{i}
mov di,offset buffer+8
mov ax,0x2901
int 0x21
mov byte ptr cs:[results+{i*36}],al
sub si,offset input{i}
mov word ptr cs:[results+{i*36+2}],si
push cs
pop ds
push cs
pop es
mov si,offset buffer
mov di,offset results+{i*36+4}
mov cx,32
rep movsb
'''
    source += f'''mov dx,offset filename
xor cx,cx
mov ah,0x3c
int 0x21
jc failed
mov bx,ax
mov dx,offset results
mov cx,{len(cases)*36}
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
filename: .asciz "PARSE.BIN"
marker: .asciz "PARSE DONE"
buffer: .space 32
results: .space {len(cases)*36}
'''
    for i, text in enumerate(cases):
        source += f'input{i}: .byte '+','.join(str(v) for v in text.encode()+b'\r')+'\n'
    (output / 'probe.s').write_text(source)
    original = args.image.read_bytes()
    before = (ROOT / 'build/logical-bpb-oem-gpldo.img').read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-fcb-parse-') as temp:
        work = pathlib.Path(temp)
        subprocess.run(['as', '--32', '-o', str(work/'p.o'), str(output/'probe.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(work/'p.com'), str(work/'p.o')], check=True)
        probe = (work/'p.com').read_bytes(); (output/'probe.com').write_bytes(probe)
        disk = Fat12(original)
        for name, data in [('PARSE.COM', probe), ('CONFIG.SYS', b'FILES=40\r\n'),
                           ('AUTOEXEC.BAT', b'@ECHO OFF\r\nPARSE\r\n')]:
            disk.replace(name, data)
        image = work/'a.img'; image.write_bytes(disk.data)
        hard = work/'c.img'; hard.write_bytes(before)
        boot(image, b'PARSE DONE' if args.runtime == 'pcdos' else b'A> ',
             [] if args.runtime == 'pcdos' else [('parse', b'PARSE DONE')],
             floppy_writable=True, hard_disk=hard, hard_disk_readonly=False,
             hard_disk_geometry=(100,16,63), startup_timeout=30)
        result = Volume(image.read_bytes()).read_file('PARSE.BIN')
        assert len(result)==len(cases)*36 and hard.read_bytes()==before and args.image.read_bytes()==original
    (output/'results.bin').write_bytes(result)
    records = []
    for i, text in enumerate(cases):
        r = result[i*36:(i+1)*36]
        assert r[4:12] == r[28:36] == b'\xcc'*8
        records.append(dict(input=text, status=r[0], consumed=int.from_bytes(r[2:4],'little'), fcb=r[12:28].hex()))
    (output/'manifest.json').write_text(json.dumps(dict(status='observed', records=records,
        probe_sha256=hashlib.sha256(probe).hexdigest(), source_sha256=hashlib.sha256(original).hexdigest(),
        scope='AH2901 punctuation/drive-prefix cases; retain flags and full localization separate'), indent=2)+'\n')
    print('Captured',len(records),'filename parses')


if __name__ == '__main__':
    main()
