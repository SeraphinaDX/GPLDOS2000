# SPDX-License-Identifier: GPL-3.0-only
"""Build isolated development diagnostic media from original sources."""
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'build/diagnostic')
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        prior = json.loads((output / 'manifest.json').read_text())
        assert prior['name'] == 'GPL-DOS 2000 development diagnostic floppy', 'Output is not a diagnostic build'
    metadata = json.loads((ROOT / 'research/probes/diagnostic-runtime.json').read_text())
    patch = ROOT / 'research/probes/diagnostic-runtime.patch'
    assert sha(patch.read_bytes()) == metadata['patch_sha256']
    base_matches = all(sha((ROOT / 'src' / name).read_bytes()) == record['base_sha256']
                       for name, record in metadata['files'].items())
    integrated_matches = all(sha((ROOT / 'src' / name).read_bytes()) == record['candidate_sha256']
                             for name, record in metadata['files'].items())
    assert base_matches or integrated_matches, 'Runtime sources differ from the validated diagnostic baseline'
    with tempfile.TemporaryDirectory(prefix='diagnostic-build-', dir=ROOT / 'build') as temporary:
        work = pathlib.Path(temporary)
        shutil.copytree(ROOT / 'src', work / 'src')
        shutil.copy2(ROOT / 'Makefile', work / 'Makefile')
        if base_matches:
            subprocess.run(['patch', '-p1', '--batch', '--forward', '-i', str(patch)], cwd=work, check=True)
        for name, record in metadata['files'].items():
            assert sha((work / 'src' / name).read_bytes()) == record['candidate_sha256'], name
        subprocess.run(['make', 'build/boot.bin', 'build/kernel.bin', 'build/command.com'], cwd=work, check=True)
        assert sha((work / 'build/kernel.bin').read_bytes()) == metadata['kernel_sha256']
        assert sha((work / 'build/command.com').read_bytes()) == metadata['command_sha256']
        for utility in ['format', 'fdisk', 'find', 'fc']:
            subprocess.run(['python3', str(ROOT / 'research/probes/buildformatutility.py'),
                            '--utility', utility, '--output', str(work / utility)], check=True)
        subprocess.run(['gcc', '-std=c89', '-Wall', '-Wextra', '-Werror', '-O2',
                        '-o', str(work / 'mkimage'), str(ROOT / 'tools/mkimage.c')], check=True)
        payload = {'KERNEL.SYS': work / 'build/kernel.bin',
                   'COMMAND.COM': work / 'build/command.com',
                   'FORMAT.EXE': work / 'format/FORMAT.EXE',
                   'FDISK.EXE': work / 'fdisk/FDISK.EXE',
                   'FIND.EXE': work / 'find/FIND.EXE',
                   'FC.EXE': work / 'fc/FC.EXE',
                   'README.TXT': ROOT / 'tools/diagnostic.txt', 'LICENSE.TXT': ROOT / 'COPYING'}
        listing = ['build/boot.bin build/kernel.bin diagnostic.img']
        listing += [name + ' ' + str(path) for name, path in payload.items() if name != 'KERNEL.SYS']
        (work / 'diagnostic.lst').write_text('\n'.join(listing) + '\n')
        subprocess.run([str(work / 'mkimage'), '@diagnostic.lst'], cwd=work, check=True)
        image = (work / 'diagnostic.img').read_bytes()
        assert len(image) == 1474560
        staging = work / 'package'
        staging.mkdir()
        (staging / 'diagnostic.img').write_bytes(image)
        for name, path in payload.items(): shutil.copy2(path, staging / name)
        shutil.copy2(work / 'build/boot.bin', staging / 'boot.bin')
        source_hashes = {str(p.relative_to(work)): sha(p.read_bytes())
                         for p in (work / 'src').rglob('*') if p.is_file()}
        report = dict(name='GPL-DOS 2000 development diagnostic floppy',
                      status='Development runtime; utility compatibility and diagnostic milestone unfinished',
                      image_sha256=sha(image), runtime_kernel_sha256=metadata['kernel_sha256'],
                      runtime_patch_sha256=metadata['patch_sha256'], sources=source_hashes,
                      payload={name: sha(path.read_bytes()) for name, path in payload.items()},
                      compiler_package_sha256=sha((ROOT / 'compiler/open-watcom-2_0-c-linux-x64').read_bytes()),
                      limitations=['FORMAT supports 1.44MB floppies and bounded FAT16 fixed volumes; wider layouts and fault handling remain incomplete',
                                   'FDISK existing-chain allocation and broader disk layouts are incomplete',
                                   'General DOS compatibility and the complete diagnostic payload remain unfinished'])
        (staging / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
        output.parent.mkdir(parents=True, exist_ok=True)
        if output.exists():
            if (output / 'diagnostic.img').read_bytes() == image and (output / 'validation.json').exists():
                shutil.copy2(output / 'validation.json', staging / 'validation.json')
            archive = pathlib.Path(tempfile.mkdtemp(prefix=output.name + '-previous-', dir=output.parent))
            output.rename(archive / 'media')
        shutil.move(str(staging), str(output))
    print('Created ' + str(output / 'diagnostic.img'))


if __name__ == '__main__': main()
