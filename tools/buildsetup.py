# SPDX-License-Identifier: GPL-3.0-only
"""Build the initial GPL-DOS 2000 development setup-floppy set."""
import hashlib
import argparse
import json
import os
import pathlib
import subprocess
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=pathlib.Path, default=ROOT)
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'build/setup')
    parser.add_argument('--diagnostic-package', type=pathlib.Path)
    args = parser.parse_args()
    runtime = args.runtime_root.resolve()
    package = ROOT / 'compiler/open-watcom-2_0-c-linux-x64'
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gpldos-setup-build-') as temporary:
        work = pathlib.Path(temporary)
        watcom = work / 'watcom'
        with zipfile.ZipFile(package) as archive:
            for name in archive.namelist():
                if name.startswith(('binl64/', 'h/', 'lib286/')):
                    assert (watcom / name).resolve().is_relative_to(watcom.resolve()), name
                    archive.extract(name, watcom)
        for path in (watcom / 'binl64').iterdir():
            if path.is_file():
                path.chmod(0o755)
        environment = dict(os.environ, WATCOM=str(watcom),
                           INCLUDE=str(watcom / 'h'),
                           PATH=str(watcom / 'binl64') + os.pathsep + os.environ['PATH'])
        subprocess.run([str(watcom / 'binl64/wcl'), '-q', '-bt=dos', '-ml',
                        '-k8192', '-fe=setup.exe', '-fo=setup.obj',
                        str(ROOT / 'src/setup.c')], cwd=work, env=environment, check=True)
        subprocess.run([str(watcom / 'binl64/wcl'), '-q', '-bt=dos', '-ml',
                        '-k8192', '-fe=find.exe', '-fo=find.obj',
                        str(ROOT / 'src/utils/find.c')], cwd=work, env=environment, check=True)
        subprocess.run([str(watcom / 'binl64/wcl'), '-q', '-bt=dos', '-ml',
                        '-k8192', '-fe=fc.exe', '-fo=fc.obj',
                        str(ROOT / 'src/utils/fc.c')], cwd=work, env=environment, check=True)
        for name in ('boot.bin', 'kernel.bin', 'command.com'):
            if args.diagnostic_package:
                source_name = {'boot.bin': 'boot.bin', 'kernel.bin': 'KERNEL.SYS', 'command.com': 'COMMAND.COM'}[name]
                source = args.diagnostic_package.resolve() / source_name
            else:
                source = runtime / 'build' / name
            (work / name).write_bytes(source.read_bytes())
        extras = []
        if args.diagnostic_package:
            diagnostic = args.diagnostic_package.resolve()
            diagnostic_manifest = json.loads((diagnostic / 'manifest.json').read_text())
            assert sha((work / 'kernel.bin').read_bytes()) == diagnostic_manifest['payload']['KERNEL.SYS']
            assert sha((work / 'command.com').read_bytes()) == diagnostic_manifest['payload']['COMMAND.COM']
            for name in ['FORMAT.EXE', 'FDISK.EXE']:
                data = (diagnostic / name).read_bytes()
                assert sha(data) == diagnostic_manifest['payload'][name]
                (work / name.lower()).write_bytes(data)
                extras.append((name, name.lower()))
        (work / 'license.txt').write_bytes((ROOT / 'COPYING').read_bytes())
        (work / 'readme.txt').write_bytes((ROOT / 'tools/setup.txt').read_bytes())
        (work / 'setup.lst').write_text(
            'boot.bin kernel.bin setup01.img\n'
            'COMMAND.COM command.com\nSETUP.EXE setup.exe\nFIND.EXE find.exe\nFC.EXE fc.exe\nREADME.TXT readme.txt\nLICENSE.TXT license.txt\n' +
            ''.join(name + ' ' + path + '\n' for name, path in extras))
        subprocess.run([str(ROOT / 'build/mkimage'), '@setup.lst'], cwd=work, check=True)
        image = (work / 'setup01.img').read_bytes()
        (output / 'setup01.img').write_bytes(image)
        report = {
            'name': 'GPL-DOS 2000 development setup',
            'status': 'initial floppy-to-floppy installer; hard-disk installation incomplete',
            'compiler_package_sha256': sha(package.read_bytes()),
            'runtime_root': str(args.diagnostic_package.resolve()) if args.diagnostic_package else str(runtime),
            'disks': [{'name': 'setup01.img', 'size': len(image), 'sha256': sha(image)}],
            'payload': {name: sha((work / source).read_bytes()) for name, source in
                        [('KERNEL.SYS', 'kernel.bin'), ('COMMAND.COM', 'command.com'), ('SETUP.EXE', 'setup.exe'),
                         ('FIND.EXE', 'find.exe'),
                         ('FC.EXE', 'fc.exe'),
                         ('README.TXT', 'readme.txt'), ('LICENSE.TXT', 'license.txt')] + extras},
            'diagnostic_package': str(args.diagnostic_package.resolve()) if args.diagnostic_package else None,
            'build': 'GNU as/ld kernel and boot; Open Watcom 16-bit C installer; native C89 image builder',
        }
        (output / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Created {output / "setup01.img"} (development floppy installer)')


if __name__ == '__main__':
    main()
