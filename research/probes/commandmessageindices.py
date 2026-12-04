# SPDX-License-Identifier: GPL-3.0-only
"""Observe boundary and zero-slot queries through COMMAND's resident gateway."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tests'))
from reference import Fat12


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    original = (ROOT/'COMMAND.COM').read_bytes()
    general = struct.unpack_from('<90H', original, 0xc71-256)
    zero_id = general.index(0)+1
    cases = [(0xc71, n) for n in (0, 1, zero_id, 90, 91, 65535)]
    cases += [(0xa1e, n) for n in (0, 1, 11, 12, 65535)]
    lines = ['.intel_syntax noprefix', '.code16', '.global _start', '_start:',
             'push cs', 'pop ds']
    for i, (table, number) in enumerate(cases):
        lines += [f'mov ax,{number}', f'mov di,{table}', 'cld',
                  'lcall cs:[provider]', f'return{i}:', 'pushf', 'pop dx']
    lines += ['mov ax,0x4c00', 'int 0x21', 'provider: .word 0x189,0xdd5']
    (out/'probe.s').write_text('\n'.join(lines)+'\n')
    subprocess.run(['as', '--32', '-o', str(out/'probe.o'), str(out/'probe.s')], check=True)
    subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(out/'probe.com'), str(out/'probe.o')], check=True)
    source = ROOT/'images/pcdos2000/disk01.img'
    source_hash = sha(source)
    disk = Fat12(source.read_bytes())
    for name, data in [('MSGBOUND.COM', (out/'probe.com').read_bytes()),
                       ('CONFIG.SYS', b'BUFFERS=15\r\n'),
                       ('AUTOEXEC.BAT', b'@ECHO OFF\r\nMSGBOUND\r\n')]:
        disk.replace(name, data)
    image = out/'probe.img'
    image.write_bytes(disk.data)

    def capture(name, points):
        checkpoints = out/(name+'.json')
        checkpoints.write_text(json.dumps(points, indent=2)+'\n')
        subprocess.run([sys.executable, str(ROOT/'research/probes/capturebootstages.py'),
                        '--output', str(out/name), '--checkpoints', str(checkpoints),
                        '--image', str(image)], check=True)
        return json.loads((out/name/'manifest.json').read_text())

    first = capture('worker', [dict(name=f'case{i}', physical=0xeec9, prefix_hex='cb')
                               for i in range(len(cases))])
    assert first['status'] == 'all declared boot checkpoints captured'
    segments = {c['registers']['ss'] for c in first['checkpoints']}
    assert len(segments) == 1
    caller = segments.pop()
    symbols = {r.split()[-1]: int(r.split()[0], 16)+256 for r in
               subprocess.check_output(['nm', '-n', str(out/'probe.o')], text=True).splitlines()
               if len(r.split()) == 3}
    second = capture('caller', [dict(name=f'case{i}', physical=caller*16+symbols[f'return{i}'],
                                    prefix_hex='9c5a') for i in range(len(cases))])
    results = []
    for i, (table, number) in enumerate(cases):
        worker = first['checkpoints'][i]['registers']
        user = second['checkpoints'][i]['registers']
        assert worker['cs'] == 0xdd5 and user['cs'] == user['ds'] == caller
        assert worker['esp']+4 == user['esp'] == 0xfffe
        assert user['eax'] == worker['eax'] == number
        assert user['edi'] == worker['edi'] and user['es'] == worker['es'] == 0xdd5
        assert user['eflags'] == worker['eflags']
        ram = (out/f'caller/case{i}/ram.bin').read_bytes()
        address = user['es']*16+user['edi']
        results.append(dict(table=table, number=number, carry=user['eflags']&1,
                            di=user['edi'], pointed_bytes_hex=ram[address:address+64].hex(),
                            worker=worker, caller=user))
    assert sha(source) == source_hash
    report = dict(status='native boundary queries and caller returns observed',
                  source_sha256=sha(ROOT/'COMMAND.COM'), source_image_sha256=source_hash,
                  probe_sha256=sha(out/'probe.com'), zero_slot_id=zero_id,
                  worker_capture_sha256=sha(out/'worker/manifest.json'),
                  caller_capture_sha256=sha(out/'caller/manifest.json'), cases=results,
                  limitations=['Eleven direct internal queries in one boot profile',
                               'Separate identical boots establish worker and caller states',
                               'No complete formatter, natural command path or file fault coverage'])
    (out/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['status'])
    for r in results:
        print(hex(r['table']), r['number'], 'CF', r['carry'], 'DI', hex(r['di']))


if __name__ == '__main__':
    main()
