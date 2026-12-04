# SPDX-License-Identifier: GPL-3.0-only
"""FCB record access compared with PC DOS, with independent FAT persistence checks."""
import hashlib
import json
import pathlib
import tempfile
from boot import boot, ROOT
from reference import Fat12
from voldata import Volume


def check(data):
    volume = Volume(data)
    payload = volume.read_file('FCBOUT.BIN')
    assert len(payload) == 3216, len(payload)
    for record in range(129):
        assert payload[record * 16:(record + 1) * 16] == bytes([record]) * 16, record
    assert payload[3200:3216] == b'Z' * 16
    assert volume.read_file('FCBIN.DAT') == bytes(i & 255 for i in range(259))
    assert volume.lookup('FCBOUT.BIN')['attributes'] & 2, 'extended FCB attribute lost'
    assert volume.read_file('FCBBLK.DAT')[:48] == bytes(range(48))
    assert volume.lookup('FCBBLK.DAT')['size'] == 80
    assert volume.mirrors_equal(), 'FAT copies disagree'


def main():
    program = (ROOT / 'build/fcbio.com').read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-fcbio-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        for native, source in ((False, ROOT / 'images/pcdos2000/disk01.img'),
                               (True, ROOT / 'build/gpldos.img')):
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('FCBIO.COM', program)
            for name in ('FCBLIFE.COM', 'FCBKID.COM', 'FCBBLOCK.COM', 'FCBEDGE.COM'):
                disk.replace(name, (ROOT / 'build' / name.lower()).read_bytes())
            disk.replace('FCBIN.DAT', bytes(i & 255 for i in range(259)))
            if not native:
                disk.replace('CONFIG.SYS', b'FILES=40\r\nFCBS=40\r\n')
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nFCBEDGE.COM\r\nFCBLIFE.COM\r\nFCBIO.COM\r\nFCBBLOCK.COM\r\n')
            image.write_bytes(disk.data)
            output = boot(image, b'A> ' if native else b'FCBBLOCK PASS',
                          [('fcbedge', b'FCBEDGE PASS'), ('fcblife', b'FCBLIFE PASS'), ('fcbio', b'FCBIO PASS'), ('fcbblock', b'FCBBLOCK PASS')] if native else (), floppy_writable=True)
            assert b'FAIL' not in output, output
            assert b'FCBLIFE PASS' in output and b'FCBEDGE PASS' in output, output
            check(image.read_bytes())
            if not native:
                reboot = Fat12(image.read_bytes())
                reboot.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nFCBIO.COM V\r\nFCBBLOCK.COM V\r\n')
                image.write_bytes(reboot.data)
            written = image.read_bytes()
            reboot_output = boot(image, b'A> ' if native else b'FCBBLKVERIFY PASS',
                                 [('fcbio v', b'FCBVERIFY PASS'), ('fcbblock v', b'FCBBLKVERIFY PASS')] if native else ())
            assert b'FAIL' not in reboot_output, reboot_output
            assert image.read_bytes() == written, 'reboot verification wrote to disk'
            assert source.read_bytes() == original
            records.append({'runtime': 'GPLDOS' if native else 'PC DOS',
                            'source_sha256': hashlib.sha256(original).hexdigest(),
                            'result_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
                            'console': (output + reboot_output).decode('ascii', errors='replace')})
    (ROOT / 'build/fcbio-results.json').write_text(json.dumps({
        'program_sha256': hashlib.sha256(program).hexdigest(),
        'programs': {name: hashlib.sha256((ROOT / 'build' / name).read_bytes()).hexdigest()
                     for name in ('fcbio.com', 'fcblife.com', 'fcbkid.com', 'fcbblock.com', 'fcbedge.com')},
        'environment': 'QEMU pc/TCG, 16 MiB; disposable writable FAT12 boot copies',
        'runs': records,
    }, indent=2) + '\n')
    print('PASS: FCB open/create/close, single/block records, EOF/padding, JFT exhaustion, exit cleanup and reboot persistence; PC DOS oracle')


if __name__ == '__main__':
    main()
