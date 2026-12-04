# SPDX-License-Identifier: GPL-3.0-only
"""Record exact supplied utility /? output on disposable reference DOS media."""
import hashlib
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from reference import Fat12
from voldata import Volume
from shelllookup import program
from boot import boot


def main():
    media = ROOT / 'images/pcdos2000/disk01.img'
    original = media.read_bytes()
    inputs = {name: (ROOT / 'DOS' / (name + '.COM')).read_bytes() for name in ['FDISK', 'FORMAT']}
    disk = Fat12(original)
    for name, data in inputs.items():
        disk.replace(name + '.COM', data)
    disk.replace('DONE.COM', program('DISK UTILITY HELP DONE'))
    disk.replace('CONFIG.SYS', b'FILES=40\r\n')
    batch = b'@ECHO OFF\r\nFORMAT.COM /? >FMTHELP.TXT\r\nFDISK.COM /? >FDHELP.TXT\r\nDONE.COM\r\n'
    disk.replace('AUTOEXEC.BAT', batch)
    with tempfile.TemporaryDirectory(prefix='gpldos-diskutil-help-') as temp:
        image = pathlib.Path(temp) / 'reference.img'
        image.write_bytes(disk.data)
        console = boot(image, b'DISK UTILITY HELP DONE', floppy_writable=True, startup_timeout=30)
        volume = Volume(image.read_bytes())
        outputs = {name: volume.read_file(name) for name in ['FMTHELP.TXT', 'FDHELP.TXT']}
    assert media.read_bytes() == original
    for name, data in inputs.items():
        assert (ROOT / 'DOS' / (name + '.COM')).read_bytes() == data
    out = ROOT / 'build/pcdos-diskutils-analysis'
    for name, data in outputs.items():
        (out / name).write_bytes(data)
    record = {'source_media_sha256': hashlib.sha256(original).hexdigest(),
              'utility_sha256': {k: hashlib.sha256(v).hexdigest() for k, v in inputs.items()},
              'batch': batch.decode(), 'outputs': {k: v.decode('cp437') for k, v in outputs.items()},
              'console': console.decode('ascii', errors='replace'),
              'environment': 'QEMU PC/AT TCG16MiB; disposable writable boot floppy; no other disks',
              'scope': 'Unmodified utilities /? return to parent batch. No partition/format mutation, exit-code assertion or full CLI compatibility.'}
    (out / 'help-reference.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record['outputs'], indent=2))


if __name__ == '__main__':
    main()
