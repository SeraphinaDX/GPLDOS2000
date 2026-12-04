# SPDX-License-Identifier: GPL-3.0-only
"""Optional supplied-Watcom build and DOS execution of original C tools."""
import hashlib
import json
import os
import pathlib
import subprocess
import tempfile
import zipfile

from boot import ROOT, boot
from reference import Fat12


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    package = ROOT / 'compiler/open-watcom-2_0-c-linux-x64'
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-watcom-') as temporary:
        work = pathlib.Path(temporary)
        watcom = work / 'watcom'
        with zipfile.ZipFile(package) as archive:
            for name in archive.namelist():
                if name.startswith(('binl64/', 'h/', 'lib286/', 'lib386/')):
                    target = (watcom / name).resolve()
                    assert target.is_relative_to(watcom.resolve()), name
                    archive.extract(name, watcom)
        for path in (watcom / 'binl64').iterdir():
            if path.is_file():
                path.chmod(0o755)
        environment = dict(os.environ, WATCOM=str(watcom),
                           INCLUDE=str(watcom / 'h'),
                           PATH=str(watcom / 'binl64') + os.pathsep + os.environ['PATH'])
        # These two tools stream their input and fit the 16-bit large model.
        for tool in ('fixture', 'mkexe', 'mkimage'):
            driver = 'wcl386' if tool == 'mkimage' else 'wcl'
            model = ['-l=dos4g'] if tool == 'mkimage' else ['-ml', '-k8192']
            source_file = ROOT / 'tools' / (tool + '.c')
            subprocess.run([str(watcom / 'binl64' / driver), '-q', '-bt=dos',
                            *model, '-fe=' + str(work / (tool + '.exe')),
                            '-fo=' + str(work / (tool + '.obj')),
                            str(source_file)],
                           env=environment, cwd=work, check=True)
        for native, source in ((False, ROOT / 'images/pcdos2000/disk01.img'),
                               (True, ROOT / 'build/gpldos.img')):
            original = source.read_bytes()
            disk = Fat12(original)
            if not native:
                for name in ('SETUP.COM', 'SETUP1.OVL', 'SETUP2.OVL', 'AV1', 'PCM1'):
                    disk.replace(name, b'')
                disk.replace('CONFIG.SYS', b'FILES=40\r\n')
                disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nWATTOOLS.COM\r\n')
            for name in ('fixture', 'mkexe'):
                disk.replace(name + '.EXE', (work / (name + '.exe')).read_bytes())
            for name in ('wattools.com', 'mzprobe.bin', 'alias.com'):
                disk.replace(name, (ROOT / 'build' / name).read_bytes())
            image = work / 'test.img'
            image.write_bytes(disk.data)
            try:
                output = boot(image, b'A> ' if native else b'WATTOOLS PASS',
                              [('wattools', b'WATTOOLS PASS')] if native else (),
                              floppy_writable=True)
            except AssertionError as error:
                log = Fat12(image.read_bytes()).read('WATTOOLS.LOG')
                raise AssertionError(f'{error}; stderr={log!r}') from error
            assert b'FAIL' not in output, output
            result = Fat12(image.read_bytes())
            for actual, expected in (('WATFILE.DAT', 'file.dat'),
                                     ('WATEMPTY.DAT', 'empty.dat'),
                                     ('WATMZ.EXE', 'mzprobe.exe'),
                                     ('WATALIAS.EXE', 'alias.exe')):
                assert result.read(actual) == (ROOT / 'build' / expected).read_bytes(), actual
            assert source.read_bytes() == original, source
            records.append({'runtime': 'GPLDOS' if native else 'PC DOS',
                            'source_sha256': digest(original),
                            'result_sha256': digest(image.read_bytes()),
                            'console': output.decode('ascii', errors='replace')})
        report = {'package_sha256': digest(package.read_bytes()),
                  'programs': {name: digest((work / (name + '.exe')).read_bytes())
                               for name in ('fixture', 'mkexe', 'mkimage')},
                  'runs': records,
                  'limits': 'mkimage DOS/4G compiled/linked only; no DOS-host compiler execution'}
        (ROOT / 'build/watcom-results.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: Watcom-built 16-bit C tools run on PC DOS and GPLDOS; outputs equal native GNU builds')


if __name__ == '__main__':
    main()
