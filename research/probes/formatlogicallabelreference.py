# SPDX-License-Identifier: GPL-3.0-only
"""Obtain a native PC DOS formatted logical-volume label fixture."""
import hashlib
import argparse
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'research/probes'), str(ROOT / 'tests')]
from formatarguments import launcher
from fdiskstatus import SCREEN
from reference import Fat12
from voldata import Volume
from boot import boot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=pathlib.Path, default=ROOT / 'build/fdisk-logical-reopen/one.img')
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'build/native-logical-format-reference')
    parser.add_argument('--exec-fcbs', action='store_true', help='Supply parsed default FCBs in the EXEC parameter block')
    parser.add_argument('--tail', default=' D: /Q /U /AUTOTEST /V:DIAGVOL')
    parser.add_argument('--utility', type=pathlib.Path, default=ROOT / 'DOS/FORMAT.COM')
    parser.add_argument('--image', type=pathlib.Path)
    parser.add_argument('--runtime', choices=['pcdos','gpldos'], default='pcdos')
    parser.add_argument('--timeout', type=int, default=60)
    parser.add_argument('--keys', default='', help='Queue BIOS keystrokes before EXEC (up to15 ASCII characters)')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    assert args.runtime == 'pcdos' or args.image is not None
    media_path = args.image or ROOT / 'images/pcdos2000/disk01.img'
    media = media_path.read_bytes()
    utility_path = args.utility
    utility_name = utility_path.name.upper()
    utility = utility_path.read_bytes()
    before = args.input.read_bytes()
    tail = args.tail
    source = launcher(tail, 'FRES.BIN')
    source = source.replace('FORMAT.COM', utility_name)
    assert len(args.keys) <= 15 and args.keys.isascii()
    if args.keys:
        queued = ''.join('mov ax,0x0500\nmov cx,%d\nint 0x16\n' % ord(key)
                         for key in args.keys)
        source = source.replace('_start:\n', '_start:\n' + queued, 1)
    if args.exec_fcbs:
        source = source.replace('mov ax,cs\nmov word ptr [params+4],ax\n', '''push cs
pop es
mov si,offset tail+1
mov di,offset first_fcb
mov ax,0x2901
int 0x21
mov ax,cs
mov word ptr [params+4],ax
mov word ptr [params+8],ax
mov word ptr [params+12],ax
mov word ptr [params+6],offset first_fcb
mov word ptr [params+10],offset second_fcb
''')
        source += '\nfirst_fcb: .space 37\nsecond_fcb: .byte 0\n.ascii "           "\n.space 25\n'
    source = source.replace('mov word ptr [record+4],ax\n', 'mov word ptr [record+4],ax\n' + SCREEN)
    source = source.replace('mov ax,0x4c00\nint 0x21\nfail:', '''mov si,offset marker
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
fail:''')
    source += '\nscreen: .space 2000\nscreen_name: .asciz "FDSTAT.TXT"\nmarker: .asciz "NATIVE FORMAT DONE"\n'
    (output / 'launcher.s').write_text(source)
    with tempfile.TemporaryDirectory(prefix='gpldos-native-logical-format-') as temporary:
        work = pathlib.Path(temporary)
        (work / 'run.s').write_text(source)
        subprocess.run(['as', '--32', '-o', str(work / 'run.o'), str(work / 'run.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(work / 'run.com'), str(work / 'run.o')], check=True)
        disk = Fat12(media)
        for name, data in [(utility_name, utility), ('RUNFMT.COM', (work / 'run.com').read_bytes()),
                           ('CONFIG.SYS', b'FILES=40\r\n'), ('AUTOEXEC.BAT', b'@ECHO OFF\r\nRUNFMT.COM\r\n')]:
            disk.replace(name, data)
        image = work / 'a.img'; image.write_bytes(disk.data)
        hard = work / 'c.img'; hard.write_bytes(before)
        report = dict(scope='FORMAT utility on disposable logical disk:', tail=tail, input_path=str(args.input),
                      runtime=args.runtime, utility_path=str(utility_path), timeout=args.timeout,
                      queued_keys=args.keys,
                      parsed_exec_fcbs=args.exec_fcbs,
                      utility_sha256=hashlib.sha256(utility).hexdigest(),
                      input_sha256=hashlib.sha256(before).hexdigest(),
                      environment='QEMU pc/TCG16MiB, BIOS100/16/63 IDE, writable disposable A:/C:')
        def capture_failure(process):
            # Native boot has not used QMP yet: retain the visible prompt before
            # boot() terminates a stalled interactive run. Never call this after
            # the GPL-DOS command loop has already negotiated QMP.
            try:
                assert process.poll() is None
                greeting = json.loads(process.stdout.readline())
                assert 'QMP' in greeting
                def request(execute, arguments=None):
                    message = dict(execute=execute)
                    if arguments is not None:
                        message['arguments'] = arguments
                    process.stdin.write(json.dumps(message).encode() + b'\n')
                    process.stdin.flush()
                    while True:
                        reply = json.loads(process.stdout.readline())
                        if 'error' in reply:
                            raise AssertionError(reply)
                        if 'return' in reply:
                            return reply['return']
                request('qmp_capabilities')
                raw = work / 'timeout-vga.bin'
                result = request('human-monitor-command',
                                 {'command-line': 'pmemsave 0xb8000 4000 "' + str(raw) + '"'})
                assert raw.exists(), result
                cells = raw.read_bytes()
                (output / 'timeout-vga.bin').write_bytes(cells)
                chars = cells[::2]
                (output / 'timeout-screen.txt').write_text('\n'.join(
                    chars[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n')
            except Exception as error:
                report['failure_screen_error'] = repr(error)
        try:
            console = boot(image, b'NATIVE FORMAT DONE' if args.runtime=='pcdos' else b'A> ',
                           [] if args.runtime=='pcdos' else [('runfmt',b'NATIVE FORMAT DONE')],
                           floppy_writable=True,
                           hard_disk=hard, hard_disk_readonly=False,
                           hard_disk_geometry=(100,16,63), startup_timeout=args.timeout,
                           command_timeout=args.timeout,
                           on_failure=capture_failure if args.runtime=='pcdos' else None)
            volume = Volume(image.read_bytes())
            result = volume.read_file('FRES.BIN')
            screen = volume.read_file('FDSTAT.TXT')
            (output / 'result.bin').write_bytes(result)
            (output / 'screen.txt').write_text('\n'.join(screen[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n')
            report.update(status='observed', exit_words=struct.unpack('<3H', result), console=console.decode(errors='replace'))
        except Exception as error:
            report.update(status='failed', error=repr(error))
        finally:
            after = hard.read_bytes()
            (output / 'logical-formatted.img').write_bytes(after)
            report['output_sha256'] = hashlib.sha256(after).hexdigest()
            (output / 'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
        assert media_path.read_bytes() == media and utility_path.read_bytes() == utility
        assert args.input.read_bytes() == before
        print(json.dumps(report))


if __name__ == '__main__': main()
