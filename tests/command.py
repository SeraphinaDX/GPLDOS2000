# SPDX-License-Identifier: GPL-3.0-only
"""Run the original standalone shell on PC DOS and GPLDOS disposable images."""
import hashlib
import json
import pathlib
import subprocess
import tempfile

from boot import ROOT, boot
from reference import Fat12
from voldata import Volume
from shelllookup import prepare, program

LAUNCHER = '''.intel_syntax noprefix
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
mov ax,0x3510
int 0x21
mov word ptr [old10],bx
mov word ptr [old10+2],es
mov dx,offset video
mov ax,0x2510
int 0x21
push cs
pop es
mov word ptr [params+4],cs
mov dx,offset filename
mov bx,offset params
mov ax,0x4b00
int 0x21
jc fail_restore
mov ah,0x4d
int 0x21
test al,al
jnz fail_restore
push ds
lds dx,dword ptr [old10]
mov ax,0x2510
int 0x21
pop ds
mov si,offset passed
jmp emit
fail_restore:
push ds
lds dx,dword ptr [old10]
mov ax,0x2510
int 0x21
pop ds
fail:
mov si,offset failed
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
video:
pushf
pusha
cmp ah,0x0e
je one
cmp ah,9
je repeated
cmp ah,0x0a
jne chain
repeated:
jcxz chain
again:
out 0xe9,al
loop again
jmp chain
one:
out 0xe9,al
chain:
popa
popf
ljmp cs:[old10]
old10: .long 0
filename: .asciz "GPLCMD.COM"
tail: .byte 0,13
params: .word 0,tail,0,0,0,0,0
passed: .asciz "CMD PARENT RESUMED"
failed: .asciz "CMD LAUNCHER FAIL"
'''


def main():
    clone = (ROOT / 'build/command.com').read_bytes()
    commands = [('echo Dollar$Text', b'Dollar$Text\r\nA> '),
                ('echo OFF', b'A> '), ('echo', b'ECHO is off\r\nA> '),
                ('echo ON', b'A> '), ('echo', b'ECHO is on\r\nA> '),
                ('pick', b'CMD CHILD\r\nA> '), ('status', b'Exit code: 07\r\nA> '),
                ('child Alpha Beta', b'CMD MZ\r\nA> '),
                ('echo Dollar$Text>OUT.TXT', b'A> '), ('type OUT.TXT', b'Dollar$Text\r\nA> '),
                ('type TEXT.TXT>COPY.TXT', b'A> '),
                ('cd longname.ext', b'A> '), ('cd', b'A:\\LONGNAME.EXT\r\nA> '),
                ('only', b'LOOKUP CHILD\r\nA> '), ('cd \\', b'A> '),
                ('missing>ABSENT.TXT', b'Bad command or file name\r\nA> '),
                ('status', b'Exit code: 00\r\nA> '),
                ('gplcmd /c pick', b'CMD CHILD\r\nA> '),
                ('status', b'Exit code: 07\r\nA> '),
                ('gplcmd /c child Alpha Beta', b'CMD MZ\r\nA> '),
                ('gplcmd /c echo nested', b'nested\r\nA> ')]
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-command-') as temp:
        directory = pathlib.Path(temp)
        (directory / 'start.s').write_text(LAUNCHER)
        subprocess.run(['as', '--32', '-o', str(directory / 'start.o'), str(directory / 'start.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'start.com'), str(directory / 'start.o')], check=True)
        for native, path in [(False, ROOT / 'images/pcdos2000/disk01.img'), (True, ROOT / 'build/gpldos.img')]:
            original = path.read_bytes()
            disk = prepare(original)
            disk.replace('GPLCMD.COM', clone)
            disk.replace('PICK.COM', program('CMD CHILD').replace(b'\xb8\x00\x4c\xcd\x21', b'\xb8\x07\x4c\xcd\x21'))
            disk.replace('CHILD.EXE', program('CMD MZ', True, ' Alpha Beta'))
            disk.replace('TEXT.TXT', b'one\r\nDollar$Text\r\ntwo\r\n')
            disk.replace('DONE.COM', program('CMD PARENT RESUMED'))
            disk.replace('START.COM', (directory / 'start.com').read_bytes())
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            # GPL-DOS now runs AUTOEXEC itself; launch its secondary shell explicitly
            # below, without the native-only BIOS debug hook in START.COM.
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\n' if native else b'@ECHO OFF\r\nSTART.COM\r\n')
            image = directory / 'a.img'
            image.write_bytes(disk.data)
            actions = ([('gplcmd', b'GPL-DOS 2000 command interpreter\r\nA> ')] if native else []) + commands
            actions.insert(1 if native else 0, ('ver', b'Reported DOS version ' + (b'3.30' if native else b'7.00') + b'\r\nA> '))
            actions += [('exit', b'A> '), ('done', b'CMD PARENT RESUMED')] if native else [('exit', b'CMD PARENT RESUMED')]
            output = boot(image, b'A> ' if native else b'GPL-DOS 2000 command interpreter\r\nA> ', actions, floppy_writable=True, command_timeout=15,
                          command_prompt_suffix=b'A> ' if native else None)
            assert b'CMD LAUNCHER FAIL' not in output and b'LOOKUP BADTAIL' not in output
            volume = Volume(image.read_bytes())
            assert volume.read_file('OUT.TXT') == b'Dollar$Text\r\n'
            assert volume.read_file('COPY.TXT') == b'one\r\nDollar$Text\r\ntwo\r\n'
            try:
                volume.lookup('ABSENT.TXT')
                raise AssertionError('Unknown command created its redirection output')
            except FileNotFoundError:
                pass
            assert volume.mirrors_equal() and path.read_bytes() == original
            records.append({'runtime': 'GPLDOS' if native else 'PC DOS',
                            'source_sha256': hashlib.sha256(original).hexdigest(),
                            'console': output.decode('ascii', errors='replace')})
            print('PASS', records[-1]['runtime'], flush=True)
    (ROOT / 'build/command-results.json').write_text(json.dumps({'command_sha256': hashlib.sha256(clone).hexdigest(),
        'records': records, 'scope': 'Original standalone secondary shell: builtins, COM/EXE lookup/tail/status, nested /C, redirection, directory and parent return. Not primary/permanent shell or full COMMAND compatibility.'}, indent=2) + '\n')


if __name__ == '__main__':
    main()
