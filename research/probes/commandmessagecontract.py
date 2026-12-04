# SPDX-License-Identifier: GPL-3.0-only
"""Export the resident message worker with explicit register/FLAGS results."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(exist_ok=False)
    baseline = ROOT/'build/pcdos-command-runtime-whole-v13'
    m = json.loads((baseline/'manifest.json').read_text())
    assert m['source_sha256'] == sha(ROOT/'COMMAND.COM')
    resident = next(r for r in m['passes'] if r['region'] == 'resident')
    assert sha(baseline/'resident.bin') == resident['image_sha256']
    evidence = {}
    for label, path in [('success', 'build/pcdos-command-message-reads-v3/manifest.json'),
                        ('missing', 'build/pcdos-command-message-failure-v2/manifest.json'),
                        ('indices', 'build/pcdos-command-message-indices-v1/manifest.json')]:
        path = ROOT/path
        proof = json.loads(path.read_text())
        assert proof['source_sha256'] == m['source_sha256']
        evidence[label] = dict(path=str(path.relative_to(ROOT)), sha256=sha(path))
    shutil.copyfile(baseline/'resident.bin', out/'resident.bin')
    shutil.copyfile(ROOT/'research/ghidra/DosWholeProgram.java', out/'analysis-script.java')
    shutil.copyfile(Path(__file__), out/'analysis-builder.py')
    (out/'seeds.txt').write_text('1101\n')
    (out/'project').mkdir()
    command = ['/opt/ghidra/support/analyzeHeadless', str(out/'project'), 'MessageContract',
               '-import', str(out/'resident.bin'), '-loader', 'BinaryLoader',
               '-loader-baseAddr', '0dd5:0000', '-processor', 'x86:LE:16:CapturedDOSFlags',
               '-cspec', 'dos-interrupt', '-noanalysis', '-scriptPath',
               str(ROOT/'research/ghidra'), '-postScript', 'DosWholeProgram.java',
               str(out/'analysis'), '0dd5', '-', '117a', str(out/'seeds.txt'),
               '-', '-', '-', '-', '1101', '-', '-', 'returning-swi',
               'command-message-registers']
    report = dict(status='message contract export running', evidence=evidence,
                  source_sha256=m['source_sha256'], resident_sha256=sha(out/'resident.bin'),
                  command=command, limitations=[
                      'Research pseudocode only; not implementation source',
                      'Gateway pushes resident DS onto the stack before worker entry',
                      'Native observations cover selected queries, not all file faults',
                      'Segmented memory and interprocedural propagation require review'])
    try:
        with (out/'console.log').open('w') as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                    env=dict(os.environ, JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
        assert result.returncode == 0 and (out/'analysis/register-contracts.csv').exists()
        report.update(status='message worker register return exported; semantic review open',
                      summary=(out/'analysis/summary.txt').read_text())
        print(report['status'])
    except Exception as error:
        report.update(status='export failed; artifacts retained', failure=repr(error))
        raise
    finally:
        (out/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
