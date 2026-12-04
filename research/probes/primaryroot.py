# SPDX-License-Identifier: GPL-3.0-only
"""Build isolated primary shell without obsolete embedded-command PSP ownership."""
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    source = ROOT / 'build/candidates/integrated-v3-commandfix'
    destination = ROOT / 'build/candidates/integrated-primary-root'
    assert not destination.exists(), 'Preserve earlier candidate evidence'
    destination.mkdir()
    for name in ['src', 'tools', 'tests']:
        shutil.copytree(source / name, destination / name)
    shutil.copy2(source / 'Makefile', destination / 'Makefile')
    path = destination / 'src/kernel.s'
    text = path.read_text()
    assert text.count('    call shell_process_initialize\n') == 1
    path.write_text(text.replace('    call shell_process_initialize\n',
        '    # COMMAND is the command PSP; do not retain the embedded-shell PSP.\n'))
    (destination / 'images').symlink_to(ROOT / 'images', target_is_directory=True)
    (destination / 'build').mkdir()
    with (destination / 'build/primary-root-build.log').open('w') as log:
        subprocess.run(['make', 'all'], cwd=destination, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    assert (source / 'build/command.com').read_bytes() == (destination / 'build/command.com').read_bytes()
    report = {'scope': 'Only omit obsolete synthetic command PSP initialization; system PSP owns bootstrap handles and loaded COMMAND inherits once. Not promoted.',
              'source_kernel_sha256': sha(source / 'build/kernel.bin'),
              'kernel_sha256': sha(destination / 'build/kernel.bin'),
              'kernel_bytes': (destination / 'build/kernel.bin').stat().st_size,
              'image_sha256': sha(destination / 'build/gpldos.img'),
              'command_sha256': sha(destination / 'build/command.com'),
              'decompilation_review': 'Existing pcdos-command-analysis/startup-followup exports and PC DOS exact configfiles oracle; no vendor code copied',
              'source_changes': {'src/kernel.s': sha(path)}}
    (destination / 'build/primary-root-manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
