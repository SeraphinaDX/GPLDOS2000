# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the packaged diagnostic image and persistent formatted media."""
import hashlib
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
from boot import boot
from voldata import Volume
from mkvol import blank
from fcbdeletes import partitioned


def main():
    package = ROOT / 'build/diagnostic'
    image = package / 'diagnostic.img'
    original = image.read_bytes()
    manifest = json.loads((package / 'manifest.json').read_text())
    assert hashlib.sha256(original).hexdigest() == manifest['image_sha256']
    volume = Volume(original)
    for name, digest in manifest['payload'].items():
        assert hashlib.sha256(volume.read_file(name)).hexdigest() == digest, name
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-diagnostic-') as temporary:
        work = pathlib.Path(temporary)
        for quick in [True, False]:
            extra = work / 'b.img'
            # Deliberately unformatted disposable media, with observable data fill.
            extra.write_bytes(bytes([0xa5])*1474560)
            hard = work / 'c.img'
            hard_before = bytes(partitioned(blank((package / 'boot.bin').read_bytes(), 24)))
            hard.write_bytes(hard_before)
            command = 'format b: /autotest /v:diagtest' + (' /q' if quick else '')
            console = boot(image, b'A> ', [
                ('format /?', b'supports 1.44 MB'),
                ('fdisk /status', b'type 06: start 63, sectors 49152'),
                ('find /i "gpl-dos" readme.txt', b'GPL-DOS 2000 development diagnostic floppy'),
                ('fc /b readme.txt readme.txt', b'FC: no differences encountered'),
                (command, b'Format complete.'),
                ('echo DIAG-PERSIST >b:\\check.txt', b'A> '),
                ('type b:\\check.txt', b'DIAG-PERSIST'),
                ('type readme.txt >b:\\copy.txt', b'A> '),
                ('fc /b readme.txt b:\\copy.txt', b'FC: no differences encountered'),
            ], extra_image=extra, extra_floppy_writable=True,
                hard_disk=hard, hard_disk_readonly=False, command_timeout=60)
            assert hard.read_bytes() == hard_before
            saved = extra.read_bytes()
            target = Volume(saved)
            payload = target.read_file('CHECK.TXT')
            assert payload.startswith(b'DIAG-PERSIST') and payload.endswith(b'\r\n'), payload
            assert target.read_file('COPY.TXT') == volume.read_file('README.TXT')
            assert saved[512:5120] == saved[5120:9728]
            assert saved[43:54] == b'DIAGTEST   ' and saved[510:512] == b'\x55\xaa'
            reboot = boot(image, b'A> ', [('type b:\\check.txt', b'DIAG-PERSIST'),
                                        ('fc /b readme.txt b:\\copy.txt', b'FC: no differences encountered')], extra_image=extra)
            assert extra.read_bytes() == saved and image.read_bytes() == original
            records.append(dict(mode='quick' if quick else 'full',
                                console=console.decode('ascii', errors='replace'),
                                reboot_console=reboot.decode('ascii', errors='replace'),
                                formatted_sha256=hashlib.sha256(saved).hexdigest(),
                                file_payload=payload.decode(), source_disk_unchanged=True,
                                hard_disk_unchanged=True, readonly_reboot_unchanged=True))
    (package / 'validation.json').write_text(json.dumps(dict(status='passed',
        image_sha256=manifest['image_sha256'], records=records,
        scope='Packaged shell/FORMAT/FDISK status, quick/full unformatted floppy format, file persistence and fresh readonly boot; no full diagnostic milestone claim'), indent=2)+'\n')
    print('PASS: packaged diagnostic quick/full format, file persistence and readonly reboot')


if __name__ == '__main__': main()
