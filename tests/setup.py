# SPDX-License-Identifier: GPL-3.0-only
"""Install onto a disposable floppy, compare every byte, then boot the result."""
import hashlib
import argparse
import json
import pathlib
import tempfile

from boot import ROOT, boot
from reference import Fat12


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=pathlib.Path, default=ROOT)
    parser.add_argument('--setup-dir', type=pathlib.Path, default=ROOT / 'build/setup')
    parser.add_argument('--primary-shell', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--diagnostic-package', type=pathlib.Path)
    args = parser.parse_args()
    runtime = args.runtime_root.resolve()
    source = args.setup_dir.resolve() / 'setup01.img'
    original = source.read_bytes()
    contents = Fat12(original)
    runtime_kernel = (args.diagnostic_package / 'KERNEL.SYS') if args.diagnostic_package else runtime / 'build/kernel.bin'
    runtime_command = (args.diagnostic_package / 'COMMAND.COM') if args.diagnostic_package else runtime / 'build/command.com'
    assert contents.read('KERNEL.SYS') == runtime_kernel.read_bytes()
    assert contents.read('COMMAND.COM') == runtime_command.read_bytes()
    assert contents.read('LICENSE.TXT') == (ROOT / 'COPYING').read_bytes()
    assert contents.read('FIND.EXE').startswith(b'MZ')
    assert contents.read('FC.EXE').startswith(b'MZ')
    manifest = json.loads((source.parent / 'manifest.json').read_text())
    disk_utilities = 'FORMAT.EXE' in manifest['payload']
    if disk_utilities:
        for name in ['FORMAT.EXE', 'FDISK.EXE']:
            assert contents.read(name).startswith(b'MZ')
            assert hashlib.sha256(contents.read(name)).hexdigest() == manifest['payload'][name]
    with tempfile.TemporaryDirectory(prefix='gpldos-setup-test-') as temporary:
        target = pathlib.Path(temporary) / 'target.img'
        sentinel = bytes([0xa5]) * 1474560
        target.write_bytes(sentinel)
        rejected = boot(source, b'A> ', [('setup.exe a: /yes', b'Usage: SETUP B:'),
                                       ('setup.exe c: /yes', b'Usage: SETUP B:')],
                        extra_image=target, extra_floppy_writable=True)
        assert target.read_bytes() == sentinel, 'invalid target changed B:'
        invalid_source = pathlib.Path(temporary) / 'invalid.img'
        invalid = bytearray(original)
        invalid[3:11] = b'INVALID '
        invalid_source.write_bytes(invalid)
        bad_source = boot(invalid_source, b'A> ',
                          [('setup.exe b: /yes', b'SETUP source is not a supported')],
                          extra_image=target, extra_floppy_writable=True)
        assert target.read_bytes() == sentinel, 'invalid source changed B:'
        assert invalid_source.read_bytes() == invalid
        cancelled = boot(source, b'A> ', [('setup.exe b:\nn', b'Installation cancelled.')],
                         extra_image=target, extra_floppy_writable=True)
        assert target.read_bytes() == sentinel, 'cancelled setup changed B:'
        protected = boot(source, b'A> ', [('setup.exe b: /yes', b'SETUP FAIL:')],
                         extra_image=target)
        assert target.read_bytes() == sentinel, 'write-protected target changed'
        installed = boot(source, b'A> ', [('setup b: /yes', b'SETUP PASS:')],
                         extra_image=target, extra_floppy_writable=True)
        assert target.read_bytes() == original, 'installed floppy differs from source'
        version = b'GPL-DOS 2000 development COMMAND' if args.primary_shell else b'GPLDOS development kernel 0.1'
        reboot_commands = [('ver', version),
                                     ('find /i "gpl-dos" readme.txt', b'GPL-DOS 2000 development setup disk'),
                                     ('find /?', b'FIND [/V] [/C] [/N] [/I] [/S]'),
                                     ('fc /b readme.txt readme.txt', b'FC: no differences encountered'),
                                     ('fc readme.txt readme.txt', b'FC: no differences encountered')]
        if disk_utilities:
            reboot_commands += [('format /?', b'supports 1.44 MB'),
                                ('fdisk /status', b'No fixed disks present.')]
        reboot = boot(target, b'A> ', reboot_commands)
        assert target.read_bytes() == original, 'reboot changed installed floppy'
        target.write_bytes(sentinel)
        confirmed = boot(source, b'A> ', [('setup.exe b:\ny', b'SETUP PASS:')],
                         extra_image=target, extra_floppy_writable=True)
        assert target.read_bytes() == original, 'confirmed install differs from source'
        assert source.read_bytes() == original, 'setup source changed'
        report_path = (ROOT / 'build/setup-results.json' if args.setup_dir.resolve() == ROOT / 'build/setup'
                       else args.setup_dir.resolve() / 'test-results.json')
        report_path.write_text(json.dumps({
            'environment': 'QEMU pc/TCG, 16 MiB; protected setup A:, disposable 1.44 MiB B:',
            'source_sha256': hashlib.sha256(original).hexdigest(),
            'runtime_kernel_sha256': hashlib.sha256(runtime_kernel.read_bytes()).hexdigest(),
            'command_sha256': hashlib.sha256(contents.read('COMMAND.COM')).hexdigest(),
            'primary_shell': args.primary_shell,
            'disk_utilities': disk_utilities,
            'installed_sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
            'console': (rejected + bad_source + cancelled + protected + installed + reboot + confirmed).decode('ascii', errors='replace'),
        }, indent=2) + '\n')
    print('PASS: setup target rejection, write protection, full verified floppy install and reboot')


if __name__ == '__main__':
    main()
