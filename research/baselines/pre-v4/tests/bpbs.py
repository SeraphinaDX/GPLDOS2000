# SPDX-License-Identifier: GPL-3.0-only
"""Native Media Check / Build BPB packets, stable buffers, errors and guards."""
import hashlib
import json
import pathlib
import sys
import tempfile
from boot import ROOT, boot
from reference import Fat12
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank


def main():
    original = (ROOT / 'build/gpldos.img').read_bytes()
    disk = Fat12(original)
    program = (ROOT / 'build/bpbtest.com').read_bytes()
    disk.replace('BPBTEST.COM', program)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-bpb-') as directory:
        directory = pathlib.Path(directory)
        a, b, c = (directory / name for name in ('a.img', 'b.img', 'c.img'))
        a.write_bytes(disk.data)
        standard = bytes(blank((ROOT / 'build/boot.bin').read_bytes()))
        invalid = bytearray(standard)
        invalid[13] = 2
        for mode in ('fat16', 'fat12', 'invalid', 'absent'):
            b.write_bytes(invalid if mode == 'invalid' else standard)
            c.write_bytes(blank((ROOT / 'build/boot.bin').read_bytes(), 24) if mode == 'fat16' else standard)
            before = {path: path.read_bytes() for path in (a, b, c)}
            command = 'bpbtest' + {'fat16': '', 'fat12': ' f', 'invalid': ' i', 'absent': ' n'}[mode]
            console = boot(a, b'A> ', [(command, b'BPBTEST PASS'), ('fileio', b'FILEIO PASS')],
                           extra_image=None if mode == 'absent' else b,
                           hard_disk=c if mode in ('fat16', 'fat12') else None,
                           hard_disk_readonly=False)
            for path, data in before.items():
                assert path.read_bytes() == data
            records.append({'mode': mode, 'console': console.decode('ascii')})
    assert (ROOT / 'build/gpldos.img').read_bytes() == original
    (ROOT / 'build/bpb-results.json').write_text(json.dumps({
        'boot_sha256': hashlib.sha256(original).hexdigest(),
        'program_sha256': hashlib.sha256(program).hexdigest(), 'runs': records}, indent=2) + '\n')
    print('PASS: native A/B/C BPBs, resident pointer lifetime, FAT-buffer preservation, invalid/absent media and packet guards')


if __name__ == '__main__':
    main()
