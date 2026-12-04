# SPDX-License-Identifier: GPL-3.0-only
"""Paired batch-reader regressions on an isolated interpreter/kernel package."""
import argparse
from pathlib import Path
from commandmatrix import run
from commandcallreference import BODIES as CALLS, FILES
from commandgotoreference import BODIES as GOTOS
from commandbatchreference import SCRIPTS


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--stem', default='batch-reader-v1')
    a = p.parse_args()
    cases = [dict(name='call-' + name, body='@ECHO OFF\r\n' + body)
             for name, body in CALLS.items() if name != 'badgoto']
    cases += [dict(name='goto-' + name, body='@ECHO OFF\r\n' + body) for name, body in GOTOS.items()]
    files = {name: body.encode() for name, body in FILES.items()}
    files['CWD.BAT'] = b'@ECHO OFF\r\nCD IFDIR\r\nECHO child-cwd\r\n'
    files['RESTORE.BAT'] = b'@ECHO OFF\r\nECHO chain-cwd\r\nCD ..\r\n'
    for depth in range(8):
        body = f'CALL D{depth+1}.BAT\r\nECHO return-{depth}\r\n' if depth < 7 else 'ECHO deepest\r\n'
        files[f'D{depth}.BAT'] = ('@ECHO OFF\r\n' + body).encode()
    cases.extend([
        dict(name='cwd-reader', body='@ECHO OFF\r\nCD IFDIR\r\nECHO moved\r\nCD ..\r\nECHO returned'),
        dict(name='called-cwd-reader', body='@ECHO OFF\r\nCALL CWD.BAT\r\nECHO parent-cwd\r\nCD ..'),
        dict(name='goto-cwd-reader', body='@ECHO OFF\r\nCD IFDIR\r\nGOTO done\r\nECHO forbidden\r\n:done\r\nECHO jumped\r\nCD ..'),
        dict(name='chain-cwd-reader', body='@ECHO OFF\r\nCD IFDIR\r\n\\RESTORE.BAT\r\nECHO forbidden'),
        dict(name='eight-call-readers', body='@ECHO OFF\r\nCALL D0.BAT\r\nECHO deepest-returned')])
    files['FIRST.BAT'] = SCRIPTS['FIRST.BAT']
    for i, (name, script) in enumerate(SCRIPTS.items()):
        filename = f'BASE{i}.BAT'
        files[filename] = script
        cases.append(dict(name='reader-' + name, body=filename))
    run(cases, a.stem, clone=not a.native, runtime='PC DOS' if a.native else 'GPL-DOS',
        files=files, target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img', capture_stderr=True)


if __name__ == '__main__':
    main()
