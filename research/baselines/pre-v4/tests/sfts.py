# SPDX-License-Identifier: GPL-3.0-only
"""Public SFT state and direct file-position edits under both runtimes."""
import pathlib
import hashlib
import json
import tempfile
from boot import boot, ROOT
from reference import Fat12


def main():
    program = (ROOT / 'build/sfttest.com').read_bytes()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-sft-') as temporary:
        image = pathlib.Path(temporary) / 'test.img'
        for native, source in ((True, ROOT / 'build/gpldos.img'),
                               (False, ROOT / 'images/pcdos2000/disk01.img')):
            original = source.read_bytes()
            disk = Fat12(original)
            disk.replace('SFTTEST.COM', program)
            disk.replace('SFT.DAT', bytes(range(64)))
            if not native:
                disk.replace('CONFIG.SYS', b'FILES=128\r\nBUFFERS=10\r\n')
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nSFTTEST.COM H\r\nSFTTEST.COM\r\n')
            image.write_bytes(disk.data)
            output = boot(image, b'A> ' if native else b'SFTTEST PASS',
                          [('sfttest h', b'SFTCAP PASS'), ('sfttest', b'SFTTEST PASS')] if native else ())
            assert b'SFTTEST FAIL' not in output
            assert b'SFTCAP PASS' in output
            assert source.read_bytes() == original
            records.append({"runtime": "GPLDOS" if native else "PC DOS",
                            "boot_source_sha256": hashlib.sha256(original).hexdigest(),
                            "console": output.decode("ascii", errors="replace")})
    (ROOT / 'build/sft-results.json').write_text(json.dumps({
        "program_sha256": hashlib.sha256(program).hexdigest(),
        "environment": "QEMU pc/TCG, 16 MiB, disposable read-only boot copies; PC DOS FILES=128",
        "runs": records,
    }, indent=2) + '\n')
    print('PASS: SFT metadata/aliases/direct positioning, 110+ opens, exhaustion/recovery and device requests; PC DOS oracle')


if __name__ == '__main__':
    main()
