# SPDX-License-Identifier: GPL-3.0-only
"""Decompile an entry segment bound to a controlled capture manifest."""
import hashlib
import argparse
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=pathlib.Path)
    parser.add_argument('output', type=pathlib.Path)
    parser.add_argument('--ip', type=lambda value: int(value, 0))
    parser.add_argument('--ds', type=lambda value: int(value, 0))
    args = parser.parse_args()
    capture, output = args.capture.resolve(), args.output.resolve()
    assert not output.exists(), 'Use a new output directory to preserve prior evidence'
    data = json.loads((capture / 'manifest.json').read_text())
    code = capture / 'entry-code-segment.bin'
    assert sha(code) == data['code_sha256']
    entry = dict(data['application_entry'])
    if args.ip is not None:
        assert 0 <= args.ip <= 0xffff
        entry['ip'] = args.ip
    if args.ds is not None:
        assert 0 <= args.ds <= 0xffff
        entry['ds'] = args.ds
    project = capture.parent / 'project'
    project.mkdir(exist_ok=True)
    script = ROOT / 'research/ghidra/RuntimeDosInspect.java'
    command = ['/opt/ghidra/support/analyzeHeadless', str(project), output.name,
               '-import', str(code), '-loader', 'BinaryLoader', '-loader-baseAddr',
               f'{entry["cs"]:04x}:0000', '-processor', 'x86:LE:16:Real Mode',
               '-noanalysis', '-scriptPath', str(script.parent), '-postScript',
               script.name, str(output), f'{entry["cs"]:04x}', f'{entry["ip"]:04x}',
               f'{entry["ds"]:04x}', '-deleteProject']
    console = output.with_suffix('.console.log')
    assert not console.exists()
    with console.open('x') as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                env=dict(os.environ, JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home'))
    files = sorted(output.glob('*'))
    report = output / 'manifest.json'
    status = 'pseudocode exported' if (output / 'unpacked-entry.c').is_file() else 'decompilation failed'
    record = {'status': status, 'returncode': result.returncode,
              'analysis_seed': entry,
              'seed_origin': 'static routine override; not observed execution' if args.ip is not None or args.ds is not None else 'captured application entry',
              'capture_manifest_sha256': sha(capture / 'manifest.json'),
              'code_sha256': sha(code), 'script_sha256': sha(script),
              'command': command, 'console_sha256': sha(console),
              'files': {p.name: sha(p) for p in files if p.is_file()},
              'scope': 'One entry function; only captured CS segment imported; not whole-program decompilation or REA Evidence.'}
    output.mkdir(exist_ok=True)
    report.write_text(json.dumps(record, indent=2) + '\n')
    print(status, flush=True)
    assert result.returncode == 0 and status == 'pseudocode exported', record


if __name__ == '__main__':
    main()
