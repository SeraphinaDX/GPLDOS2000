# SPDX-License-Identifier: GPL-3.0-only
"""Boot isolated shell candidate and exercise four user EXEC contexts."""
import hashlib
import argparse
import json
import pathlib
import subprocess
import tempfile
from boot import ROOT, boot
from reference import Fat12


def fixture(number):
    last = number == 4
    return '''.intel_syntax noprefix
.code16
.global _start
_start:
cli
mov sp,0x2000
sti
mov bx,0x200
mov ah,0x4a
int 0x21
jc fail
mov word ptr [params+4],cs
mov dx,offset name
mov bx,offset params
mov ax,0x4b00
int 0x21
''' + ('''jnc fail
cmp ax,8
jne fail
''' if last else '''jc fail
mov ah,0x4d
int 0x21
test ax,ax
jnz fail
''') + f'''mov dx,offset passed
mov ah,9
int 0x21
mov ax,0x4c00
int 0x21
fail:
mov dx,offset failed
mov ah,9
int 0x21
mov ax,0x4c01
int 0x21
name: .asciz "LEVEL{number+1}.COM"
tail: .byte 0,13
params: .word 0,tail,0,0,0,0,0
passed: .asciz "LEVEL {number} PASS\\r\\n$"
failed: .asciz "LEVEL {number} FAIL\\r\\n$"
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('legacy_directory', nargs='?', type=pathlib.Path)
    parser.add_argument('--package', type=pathlib.Path)
    parser.add_argument('--output', type=pathlib.Path)
    parser.add_argument('--prompt', default='A> ')
    args = parser.parse_args()
    source = (args.package.resolve()/'gpldos-boot.img' if args.package else
              args.legacy_directory.resolve()/'build/gpldos.img' if args.legacy_directory else
              ROOT/'build/candidates/primary-shell/build/gpldos.img')
    original = source.read_bytes()
    disk = Fat12(original)
    with tempfile.TemporaryDirectory(prefix='gpldos-primary-') as tmp:
        tmp = pathlib.Path(tmp)
        for n in range(1,5):
            (tmp / 'level.s').write_text(fixture(n))
            subprocess.run(['as','--32','-o',str(tmp/'level.o'),str(tmp/'level.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'level.com'),str(tmp/'level.o')],check=True)
            disk.replace(f'LEVEL{n}.COM',(tmp/'level.com').read_bytes())
        # Present but must be rejected as a fifth user context, before loading.
        disk.replace('LEVEL5.COM',b'\xb8\x00\x4c\xcd\x21')
        image=tmp/'test.img'; image.write_bytes(disk.data)
        actions=[('exit',b'A> '),('level1',b'LEVEL 1 PASS\r\nA> '),('status',b'Exit code: 00\r\nA> '),('level1',b'LEVEL 1 PASS\r\nA> '),('exit',b'A> ')]
        prompt=args.prompt.encode('ascii')
        actions=[(cmd,response.replace(b'A> ',prompt)) for cmd,response in actions]
        output=boot(image,b'GPL-DOS 2000 command interpreter\r\n'+prompt,actions,floppy_writable=True,command_prompt_suffix=prompt)
        assert b'FAIL' not in output
        for n in range(1,5): assert output.count(f'LEVEL {n} PASS'.encode())==2
    assert source.read_bytes()==original
    destination = args.output or (source.parent/'primary-shell-results.json' if args.package or args.legacy_directory else ROOT/'build/primary-shell-results.json')
    destination.write_text(json.dumps({'status':'passed','image_sha256':hashlib.sha256(original).hexdigest(),'console':output.decode('ascii',errors='replace'),'scope':'Startup COMMAND /P, repeated EXIT suppression, four user levels twice, fifth rejected with error8, status0; no shell reload or missing-shell assertions yet'},indent=2)+'\n')
    print('PASS primary shell and four user nesting contexts')


if __name__=='__main__': main()
