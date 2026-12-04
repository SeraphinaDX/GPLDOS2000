# SPDX-License-Identifier: GPL-3.0-only
"""Run the shared write/truncate oracle on an isolated boot package."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from boot import ROOT, boot
from reference import Fat12
from writes import check
sys.path.insert(0, str(ROOT / 'tools'))
from mkvol import blank


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    source = a.package / 'gpldos-boot.img'
    original = source.read_bytes()
    rows = []
    with tempfile.TemporaryDirectory(prefix='candidate-writes-') as temp:
        work = Path(temp)
        for size in (None, 24):
            disk = Fat12(original)
            disk.replace('WRTTEST.COM', (ROOT / 'build/wrttest.com').read_bytes())
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nWRTTEST.COM\r\n')
            image, target = work / 'a.img', work / 'c.img'
            image.write_bytes(disk.data)
            target.write_bytes(blank((a.package / 'boot.bin').read_bytes(), size))
            output = boot(image, b'WRTTEST PASS', hard_disk=target, hard_disk_readonly=False)
            written = target.read_bytes()
            digest = check(written)
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nWRTTEST.COM v\r\n')
            image.write_bytes(disk.data)
            reboot = boot(image, b'WRTTEST PASS', hard_disk=target, hard_disk_readonly=False)
            assert target.read_bytes() == written
            rows.append(dict(volume_bytes=len(written), data_sha256=digest,
                             console=output.decode(errors='replace'), reboot_console=reboot.decode(errors='replace')))
    assert source.read_bytes() == original
    report = dict(status='passed', image_sha256=hashlib.sha256(original).hexdigest(),
                  probe_sha256=hashlib.sha256((ROOT / 'build/wrttest.com').read_bytes()).hexdigest(), rows=rows,
                  limitations=['Shared WRTTEST checks on FAT12/FAT16; not full write or fault coverage'])
    a.output.write_text(json.dumps(report, indent=2) + '\n')
    print('FAT12/FAT16 writes and reboot verification passed')


if __name__ == '__main__':
    main()
