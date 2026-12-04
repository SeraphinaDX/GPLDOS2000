# SPDX-License-Identifier: GPL-3.0-only
"""Promote a fully tested original runtime while retaining its previous baseline."""
import argparse
import difflib
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate', type=pathlib.Path, required=True)
    parser.add_argument('--archive', type=pathlib.Path, required=True)
    parser.add_argument('--report', type=pathlib.Path, required=True)
    args = parser.parse_args()
    candidate = args.candidate.resolve(); archive = args.archive.resolve()
    assert candidate.is_relative_to(ROOT/'build/candidates')
    assert archive.is_relative_to(ROOT/'research/baselines')
    assert not archive.exists() and not args.report.exists()
    validation = candidate/'build/full-validation.json'
    results = json.loads(validation.read_text())
    assert results['status'] == 'passed' and results['commands_total'] == 85
    assert len(results['records']) == 85 and all(r['returncode'] == 0 for r in results['records'])
    assert not results['changed_inputs'] and not results['excluded']
    assert results['log_sha256'] == sha(candidate/'build/full-validation.log')
    frozen = json.loads((candidate/'build/full-inputs.json').read_text())
    assert all((candidate/name).is_file() and sha(candidate/name) == digest for name,digest in frozen.items())
    assert results['kernel_sha256'] == sha(candidate/'build/kernel.bin')
    sys.path.insert(0, str(ROOT/'tests'))
    from reference import Fat12
    assert Fat12((candidate/'build/gpldos.img').read_bytes()).read('COMMAND.COM') == (candidate/'build/command.com').read_bytes()
    sources = [p for p in (candidate/'src').rglob('*') if p.is_file()]
    changed = [p.relative_to(candidate/'src') for p in sources
               if (ROOT/'src'/p.relative_to(candidate/'src')).read_bytes() != p.read_bytes()]
    assert changed
    archive.mkdir()
    shutil.copytree(ROOT/'src', archive/'src')
    retained = ['Makefile', 'README.md', 'tools/builddiagnostic.py',
                'research/DIAGNOSTIC.md', 'research/probes/diagnostic-runtime.patch',
                'research/probes/diagnostic-runtime.json', 'build/kernel.bin',
                'build/command.com', 'build/boot.bin', 'build/gpldos.img',
                'build/setup-results.json']
    for directory, image in [('diagnostic','diagnostic.img'), ('setup','setup01.img'),
                             ('setup-diagnostic','setup01.img')]:
        retained += ['build/'+directory+'/'+name for name in [image, 'manifest.json',
                     'validation.json', 'test-results.json', 'reproducibility.json']]
    for name in retained:
        source = ROOT/name
        if not source.is_file(): continue
        target = archive/name; target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
    baseline = dict(status='Previous main source and tested media preserved; utility source may be newer than packaged utility',
                    files={str(p.relative_to(archive)):sha(p) for p in archive.rglob('*') if p.is_file()})
    (archive/'manifest.json').write_text(json.dumps(baseline,indent=2)+'\n')
    patch = ''; records = {}
    for name in changed:
        old = ROOT/'src'/name; new = candidate/'src'/name
        records[str(name)] = dict(base_sha256=sha(old),candidate_sha256=sha(new))
        patch += ''.join(difflib.unified_diff(old.read_text().splitlines(True),new.read_text().splitlines(True),
                         fromfile='a/src/'+str(name),tofile='b/src/'+str(name)))
    patch_path = ROOT/'research/probes/diagnostic-runtime.patch'
    patch_path.write_text(patch)
    metadata = dict(scope='Original runtime verified by full85-command regression; DOS/diagnostic milestone incomplete',
                    files=records, patch_sha256=sha(patch_path),
                    kernel_sha256=sha(candidate/'build/kernel.bin'),
                    command_sha256=sha(candidate/'build/command.com'), integrated_to_main=True,
                    validation=str(validation.relative_to(ROOT)),
                    previous_baseline=str(archive.relative_to(ROOT)))
    (ROOT/'research/probes/diagnostic-runtime.json').write_text(json.dumps(metadata,indent=2)+'\n')
    for name in changed:
        (ROOT/'src'/name).write_bytes((candidate/'src'/name).read_bytes())
    assert all((ROOT/'src'/p.relative_to(candidate/'src')).read_bytes()==p.read_bytes() for p in sources)
    logpath = args.report.with_suffix('.log')
    with logpath.open('x') as log:
        subprocess.run(['make','-B','all'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
    for name in ['kernel.bin','command.com','boot.bin','gpldos.img']:
        assert (ROOT/'build'/name).read_bytes()==(candidate/'build'/name).read_bytes(),name
    report = dict(status='passed',candidate=str(candidate.relative_to(ROOT)),
                  archive=str(archive.relative_to(ROOT)),changed_sources=[str(p) for p in changed],
                  full_validation_sha256=sha(validation),build_log_sha256=sha(logpath),
                  patch_sha256=sha(patch_path),byte_identical_tested_artifacts=True,
                  artifacts={name:sha(ROOT/'build'/name) for name in ['kernel.bin','command.com','boot.bin','gpldos.img']},
                  scope='Source/runtime integration only; diagnostic/setup packages need rebuild/tests; milestone incomplete')
    args.report.write_text(json.dumps(report,indent=2)+'\n')
    print('PASS: promoted',len(changed),'source files; kernel/shell/boot/image match tested candidate')


if __name__=='__main__':
    main()
