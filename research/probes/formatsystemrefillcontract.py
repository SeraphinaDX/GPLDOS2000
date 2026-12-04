# SPDX-License-Identifier: GPL-3.0-only
"""Retain byte-backed refill error/retry contracts from whole FORMAT export."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    base = ROOT / 'build/pcdos-format-whole-v8'
    code = (base / 'code-memory.bin').read_bytes()
    listing = {}
    for line in (base / 'analysis/listing.asm').read_text().splitlines():
        address, text = line.split('  ', 1)
        segment, offset = (int(x, 16) for x in address.split(':'))
        listing[segment * 16 + offset - 0x11f30] = text
    assertions = {
        0x7496: '9ce815049dc3',  # PUSHF; CALL78AF; POPF; RET
        0x78af: 'b43ecd21c3',    # DOS close; RET
        0x77ce: 'e814011f7305e8bffceba2',
    }
    for start, expected in assertions.items():
        raw = bytes.fromhex(expected)
        assert code[start:start+len(raw)] == raw

    def target(ip):
        size = 3 if code[ip] in (0xe8, 0xe9) else 2
        return (ip + size + int.from_bytes(code[ip+1:ip+size],
                                          'little', signed=True)) & 0xffff

    expected_edges = {0x77ce: 0x78e5, 0x77d2: 0x77d9,
                      0x77d4: 0x7496, 0x7497: 0x78af,
                      0x77d7: 0x777b, 0x777f: 0x2f3a,
                      0x7782: 0x777b, 0x77ea: 0x772a}
    for ip, destination in expected_edges.items():
        assert target(ip) == destination
    required = {
        0x77c9: 'PUSH DS', 0x77d1: 'POP DS',
        0x777b: 'MOV AH,0xd', 0x777d: 'INT 0x21',
        0x7784: 'MOV BX,word ptr DS:[BP + 0x0]',
        0x7794: 'INT 0x21', 0x7796: 'POP DX',
        0x77e0: 'INT 0x21',
        0x77e2: 'MOV word ptr DS:[BP + 0x8],AX',
        0x77e6: 'MOV word ptr DS:[BP + 0xa],DX',
    }
    for ip, text in required.items():
        assert listing[ip] == text
    report = dict(
        status='byte-backed refill cleanup and retry edges verified',
        code_sha256=hashlib.sha256(code).hexdigest(),
        byte_assertions={f'{ip:04x}': raw for ip, raw in assertions.items()},
        edges=[dict(site=f'{ip:04x}', target=f'{dest:04x}', instruction=listing[ip])
               for ip, dest in expected_edges.items()],
        instruction_assertions={f'{ip:04x}': text for ip, text in required.items()},
        findings=[
            'Read helper CF1 restores DS, closes current BX via7496/78AF and retries at777B',
            '7496 preserves incoming FLAGS across DOS close; close error does not replace the incoming read status',
            'Retry issues DOS reset, calls2F3A and repeats while that helper returns CF1; no fixed retry count appears in this local loop',
            'After retry success, source handle is reloaded from DS:BP before seek/read',
            'Absolute seek7794 has no immediate status check; position query77E0 stores AX:DX without a status branch'],
        limitations=[
            'Static bounded control flow, not runtime read-error recovery',
            '2F3A effects, nonlocal exits and media prompts are outside this contract',
            'Close/reset/DOS register preservation and reopening behavior are not proven here',
            'Failed query may alter stored position; resulting execution remains untested'])
    args.output.mkdir(exist_ok=False)
    (args.output/'audit.json').write_text(json.dumps(report, indent=2)+'\n')
    (args.output/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
    print('PASS: refill cleanup, preserved FLAGS and bounded retry edges')


if __name__ == '__main__':
    main()
