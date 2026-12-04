# SPDX-License-Identifier: GPL-3.0-only
"""Capture supplied interactive FDISK screens on a disposable IDE image.

Keys are explicit QEMU key names. Disk changes are recorded, never propagated
to source media. This is a research capture, not a clone acceptance test.
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools')]
from reference import Fat12
from fcbdeletes import partitioned
from mkvol import blank
from boot import KEYS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--keys', nargs='*', default=[])
    parser.add_argument('--inactive', action='store_true')
    parser.add_argument('--utility', type=pathlib.Path)
    parser.add_argument('--runtime', choices=['pcdos', 'gpldos'], default='pcdos')
    parser.add_argument('--image', type=pathlib.Path)
    parser.add_argument('--empty', action='store_true')
    parser.add_argument('--cylinders', type=int, default=50)
    parser.add_argument('--pad-cylinders', type=int)
    parser.add_argument('--key-delay', type=float, default=0.3)
    parser.add_argument('--label')
    parser.add_argument('--hard-source', type=pathlib.Path)
    parser.add_argument('--mutate-sector', type=int)
    parser.add_argument('--mutate-after-key', type=int)
    parser.add_argument('--tail', default='', help='Optional utility command tail')
    parser.add_argument('--initial-text', default='Enter choice')
    parser.add_argument('--final-text', help='Wait for this screen text after all keys')
    parser.add_argument('--final-timeout', type=float, default=180)
    parser.add_argument('--save-disk', action='store_true')
    parser.add_argument('--launcher', type=pathlib.Path,
                        help='Run an original capture launcher instead of the utility command')
    args = parser.parse_args()
    assert (args.mutate_sector is None) == (args.mutate_after_key is None)
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    media = args.image or ROOT / ('build/gpldos.img' if args.runtime == 'gpldos' else 'images/pcdos2000/disk01.img')
    original = media.read_bytes()
    utility_path = (args.utility or ROOT / 'DOS/FDISK.COM').resolve()
    utility = utility_path.read_bytes()
    utility_name = utility_path.name.upper()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-fdisk-menu-') as temp:
        work = pathlib.Path(temp)
        disk = Fat12(original)
        disk.replace(utility_name, utility)
        disk.replace('CONFIG.SYS', b'FILES=40\r\n')
        utility_command = utility_name + args.tail
        if args.launcher:
            disk.replace('RUNFMT.COM', args.launcher.read_bytes())
            utility_command = 'RUNFMT.COM'
        disk.replace('AUTOEXEC.BAT', ('@ECHO OFF\r\n' + utility_command + '\r\n').encode())
        floppy = work / 'a.img'
        floppy.write_bytes(disk.data)
        before = bytes(partitioned(blank((ROOT / 'build/boot.bin').read_bytes(), 24)))
        if args.pad_cylinders:
            assert not args.empty and 2 <= args.pad_cylinders <= 1024
            assert len(before) <= args.pad_cylinders * 16 * 63 * 512
            before = before.ljust(args.pad_cylinders * 16 * 63 * 512, b'\0')
        if args.empty:
            assert 2 <= args.cylinders <= 1024
            before = bytes(args.cylinders * 16 * 63 * 512)
        if args.hard_source:
            assert not (args.empty or args.pad_cylinders or args.inactive or args.label)
            before = args.hard_source.read_bytes()
        if args.inactive:
            changed = bytearray(before)
            changed[446] = 0
            before = bytes(changed)
        if args.label:
            assert not args.empty and 1 <= len(args.label) <= 11
            changed = bytearray(before)
            start = int.from_bytes(changed[454:458], 'little') * 512
            word = lambda offset: int.from_bytes(changed[start+offset:start+offset+2], 'little')
            root = start + 512 * (word(14) + changed[start+16] * word(22))
            assert changed[root] == 0
            changed[root:root+11] = args.label.encode('ascii').ljust(11, b' ')
            changed[root+11] = 8
            before = bytes(changed)
        hard = work / 'c.img'
        hard.write_bytes(before)
        command = ['qemu-system-i386', '-machine', 'pc', '-accel', 'tcg',
                   '-m', '16M', '-display', 'none', '-serial', 'none',
                   '-monitor', 'none', '-no-reboot', '-boot', 'a', '-qmp', 'stdio',
                   '-drive', f'file={floppy},format=raw,if=floppy,index=0',
                   '-drive', f'file={hard},format=raw,if=ide,index=0',
                   '-global', f'ide-hd.cyls={len(before)//512//1008}',
                   '-global', 'ide-hd.heads=16', '-global', 'ide-hd.secs=63',
                   '-global', 'ide-hd.bios-chs-trans=none']
        process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            json.loads(process.stdout.readline())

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

            def capture(name):
                path = work / 'screen.bin'
                request('human-monitor-command', {'command-line':
                        f'pmemsave 0xb8000 4000 "{path}"'})
                raw = path.read_bytes()
                text = '\n'.join(raw[i:i+160:2].decode('cp437').rstrip()
                                 for i in range(0, 4000, 160)) + '\n'
                (output / (name + '.bin')).write_bytes(raw)
                (output / (name + '.txt')).write_text(text)
                return text

            deadline = time.monotonic() + 30
            launched = False
            while True:
                text = capture('initial')
                if args.initial_text in text:
                    break
                if args.runtime == 'gpldos' and not launched and 'A>' in text:
                    for character in [*utility_command.lower(), '\n']:
                        key = KEYS.get(character, character)
                        request('human-monitor-command', {'command-line': f'sendkey {key} 1'})
                        time.sleep(0.03)
                    launched = True
                assert time.monotonic() < deadline, text
                time.sleep(0.2)
            records.append(dict(screen='initial', text=text,
                                disk_sha256=hashlib.sha256(hard.read_bytes()).hexdigest()))
            for index, key in enumerate(args.keys):
                request('human-monitor-command', {'command-line': f'sendkey {key} 1'})
                time.sleep(args.key_delay)
                if index == args.mutate_after_key:
                    assert 0 <= args.mutate_sector * 512 < len(before)
                    with hard.open('r+b') as changed:
                        changed.seek(args.mutate_sector * 512)
                        value = changed.read(1)
                        changed.seek(args.mutate_sector * 512)
                        changed.write(bytes([value[0] ^ 1]))
                if process.poll() is not None:
                    records.append(dict(key=key, text='QEMU exited after guest restart request',
                                        process_exit=process.returncode,
                                        disk_sha256=hashlib.sha256(hard.read_bytes()).hexdigest()))
                    break
                text = capture(f'key-{index:02d}-{key}')
                records.append(dict(key=key, text=text,
                                    disk_sha256=hashlib.sha256(hard.read_bytes()).hexdigest()))
            if args.final_text:
                deadline = time.monotonic() + args.final_timeout
                while args.final_text not in text:
                    assert time.monotonic() < deadline, text
                    time.sleep(0.2)
                    text = capture('final')
                records.append(dict(screen='final', text=text,
                                    disk_sha256=hashlib.sha256(hard.read_bytes()).hexdigest()))
        except Exception as error:
            # Preserve failed interactive experiments too. A wrong expected
            # screen must not discard an otherwise completed disk mutation.
            if args.save_disk:
                (output / 'disk-after.img').write_bytes(hard.read_bytes())
            (output / 'failure.json').write_text(json.dumps(dict(
                status='failed', error=repr(error), tail=args.tail,
                hard_source=str(args.hard_source) if args.hard_source else None,
                source_sha256=hashlib.sha256(before).hexdigest(),
                output_sha256=hashlib.sha256(hard.read_bytes()).hexdigest(),
                screens=records), indent=2) + '\n')
            raise
        finally:
            process.terminate()
            try:
                _, errors = process.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                _, errors = process.communicate()
            assert process.returncode in (0, -15), errors
        after = hard.read_bytes()
        if args.launcher:
            (output / 'floppy-after.img').write_bytes(floppy.read_bytes())
        if args.save_disk:
            (output / 'disk-after.img').write_bytes(after)
        for offset in range(0, len(before), 512):
            if before[offset:offset+512] != after[offset:offset+512]:
                (output / ('sector-%08d-before.bin' % (offset // 512))).write_bytes(before[offset:offset+512])
                (output / ('sector-%08d-after.bin' % (offset // 512))).write_bytes(after[offset:offset+512])
        (output / 'disk-before-mbr.bin').write_bytes(before[:512])
        (output / 'disk-after-mbr.bin').write_bytes(after[:512])
        manifest = dict(scope='Interactive utility disposable-image capture', runtime=args.runtime,
                        tail=args.tail, initial_text=args.initial_text, final_text=args.final_text,
                        utility_path=str(utility_path),
                        utility_sha256=hashlib.sha256(utility).hexdigest(),
                        source_media_sha256=hashlib.sha256(original).hexdigest(),
                        disk_before_sha256=hashlib.sha256(before).hexdigest(),
                        disk_after_sha256=hashlib.sha256(after).hexdigest(),
                        disk_unchanged=before == after, inactive_fixture=args.inactive,
                        empty_fixture=args.empty, key_delay=args.key_delay,
                        fixture_cylinders=args.cylinders if args.empty else None,
                        pad_cylinders=args.pad_cylinders,
                        label_fixture=args.label,
                        hard_source=str(args.hard_source) if args.hard_source else None,
                        injected_sector=args.mutate_sector, injected_after_key=args.mutate_after_key,
                        changed_bytes=sum(a != b for a, b in zip(before, after)),
                        changed_sectors=[i // 512 for i in range(0, len(before), 512)
                                         if before[i:i+512] != after[i:i+512]],
                        command=command, screens=records)
        (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        assert media.read_bytes() == original
        assert utility_path.read_bytes() == utility
        if args.hard_source: assert args.hard_source.read_bytes() == before
        print(json.dumps(dict(output=str(output), disk_unchanged=before == after)))


if __name__ == '__main__':
    main()
