# SPDX-License-Identifier: GPL-3.0-only
"""Build the original absolute-I/O candidate without mutating main source."""
import hashlib
import argparse
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=pathlib.Path)
    parser.add_argument('patch',nargs='?',type=pathlib.Path,default=ROOT/'research/probes/absoluteio-candidate.patch')
    baseline=ROOT/'research/baselines/pre-v4'
    parser.add_argument('--source-root',type=pathlib.Path,default=baseline if baseline.exists() else ROOT)
    args=parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    assert not any(work.iterdir()), 'Preserve prior candidate artifacts'
    source=args.source_root.resolve()
    manifest=source/'manifest.json'
    if manifest.exists():
        for name,digest in json.loads(manifest.read_text())['source_sha256'].items():
            assert hashlib.sha256((source/name).read_bytes()).hexdigest()==digest, name
    shutil.copytree(source / 'src', work / 'src')
    (work / 'build').mkdir()
    patch = args.patch.resolve()
    result = subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', str(patch)],
                            cwd=work, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    subprocess.run(['as', '--32', '-o', 'build/kernel.o', 'src/kernel.s'], cwd=work, check=True)
    subprocess.run(['ld', '-T', 'src/kernel.ld', '-o', 'build/kernel.bin', 'build/kernel.o'], cwd=work, check=True)
    kernel = (work / 'build/kernel.bin').read_bytes()
    report = {'patch_sha256': hashlib.sha256(patch.read_bytes()).hexdigest(),
              'source_root':str(source),
              'kernel_sha256': hashlib.sha256(kernel).hexdigest(), 'kernel_bytes': len(kernel),
              'patch_output': result.stdout,
              'source_sha256': {str(p.relative_to(work)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in sorted((work / 'src').rglob('*')) if p.is_file()},
              'scope': 'Isolated initial classic/packet INT25/26 candidate; main and setup unchanged.'}
    (work / 'build/replay.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['kernel_sha256'])


if __name__ == '__main__':
    main()
