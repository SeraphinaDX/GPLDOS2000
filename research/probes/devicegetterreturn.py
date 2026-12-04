# SPDX-License-Identifier: GPL-3.0-only
"""Model the observed built-in getter success AX from its caller buffer offset."""
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    source = ROOT / 'build/candidates/device-getter'
    target = ROOT / 'build/candidates/device-getter-return'
    assert not target.exists(), 'Preserve earlier evidence'
    target.mkdir()
    for name in ['src', 'tools', 'tests']:
        shutil.copytree(source / name, target / name)
    shutil.copy2(source / 'Makefile', target / 'Makefile')
    path = target / 'src/deviceparams.inc'
    text = path.read_text()
    before = '    rep movsb\n    jmp success\n'
    assert text.count(before) == 1
    path.write_text(text.replace(before, '''    rep movsb
    # PC DOS's generic return reads a packet word spanning the device-header
    # high byte and buffer-offset low byte. Built-in header006B has high byte0.
    mov ax,word ptr ss:[bp+10]
    shl ax,8
    mov word ptr ss:[bp+14],ax
    jmp success
''', 1))
    (target / 'build').mkdir()
    (target / 'images').symlink_to(ROOT / 'images', target_is_directory=True)
    with (target / 'build/build.log').open('w') as log:
        subprocess.run(['make', 'all'], cwd=target, stdout=log, stderr=subprocess.STDOUT, check=True)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    report = {'kernel_sha256': sha(target / 'build/kernel.bin'),
              'kernel_bytes': (target / 'build/kernel.bin').stat().st_size,
              'source_kernel_sha256': sha(source / 'build/kernel.bin'),
              'builder_sha256': sha(pathlib.Path(__file__)),
              'scope': 'Built-in0860 success AX only; inherited getter limits remain. Not promoted.',
              'decompilation': 'build/pcdos-deviceparameter-return/manifest.json',
              'formula': 'AX=(caller DX low byte)<<8 for the measured built-in block header006B'}
    (target / 'build/manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
