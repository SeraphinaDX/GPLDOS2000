# SPDX-License-Identifier: GPL-3.0-only
"""Resume a stopped candidate run without changing its frozen inputs."""
import argparse
import datetime
import hashlib
import json
import pathlib
import subprocess
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('worktree', type=pathlib.Path)
    args = parser.parse_args()
    work = args.worktree.resolve()
    original = work / 'build/integration.json'
    prior = json.loads(original.read_text())
    frozen = json.loads((work / 'build/integration-start.json').read_text())

    def changes():
        return [name for name, digest in frozen.items()
                if not (work / name).is_file() or sha(work / name) != digest]

    assert not changes(), changes()
    assert sha(work / 'build/kernel.bin') == prior['kernel_sha256']
    assert prior['status'] == 'failed' and prior['results'][-1]['returncode'] != 0
    body = (work / 'Makefile').read_text().split('test: all build/fcbdel.com\n', 1)[1].split('\nreference-test:', 1)[0]
    commands = [line.strip().split() for line in body.splitlines()
                if line.startswith('\tpython3 tests/')
                and line.strip().split()[1] not in prior['excluded']]
    completed = prior['results'][:-1]
    assert [row['command'] for row in completed] == commands[:len(completed)]
    report = work / 'build/integration-resume.json'
    logpath = work / 'build/integration-resume.log'
    assert not report.exists() and not logpath.exists(), 'Preserve existing resume evidence'
    results = []

    def save(status):
        report.write_text(json.dumps({
            'status': status, 'original_report_sha256': sha(original),
            'kernel_sha256': prior['kernel_sha256'],
            'prior_pass_count': len(completed), 'expected_selected_count': len(commands),
            'results': results, 'excluded': prior['excluded'],
            'changed_inputs': changes(), 'log_sha256': sha(logpath),
            'updated_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'scope': 'Segmented selected regression. Original failed attempt is retained; excluded checks and original failure are not erased.'
        }, indent=2) + '\n')

    with logpath.open('x') as log:
        for command in commands[len(completed):]:
            start = time.monotonic()
            log.write(' '.join(command) + '\n')
            log.flush()
            rc = subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT).returncode
            results.append({'command': command, 'returncode': rc,
                            'seconds': round(time.monotonic() - start, 3)})
            log.flush()
            save('running' if rc == 0 else 'failed')
            print(command[1], rc, flush=True)
            if rc:
                raise SystemExit(rc)
    save('selected checks passed; full suite incomplete' if not changes() else 'inputs changed')
    assert not changes(), changes()


if __name__ == '__main__':
    main()
