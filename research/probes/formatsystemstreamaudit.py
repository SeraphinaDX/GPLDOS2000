# SPDX-License-Identifier: GPL-3.0-only
"""Bounded caller and full-buffer branch audit of recovered FORMAT code.

Research evidence only. Relative targets come from instruction bytes, avoiding
the saved listing's alternate segment:offset presentation.
"""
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

    def relative(ip):
        opcode = code[ip]
        size = 3 if opcode in (0xe8, 0xe9) else 2
        assert opcode in (0xe8, 0xe9, 0xeb) or 0x70 <= opcode <= 0x7f
        return (ip + size + int.from_bytes(code[ip+1:ip+size],
                                          'little', signed=True)) & 0xffff

    calls = [(ip, relative(ip)) for ip in listing if code[ip] == 0xe8]
    streaming = [(ip, target) for ip, target in calls
                 if target in (0x772a, 0x773a, 0x7766)]
    assert streaming == [(0x75c3, 0x773a), (0x7624, 0x7766),
                         (0x763b, 0x773a), (0x769c, 0x7766),
                         (0x76b3, 0x773a)]
    copy_callers = [ip for ip, target in calls if target == 0x758c]
    assert copy_callers == [0x3462]
    branches = []
    for test, branch, mask, destination, write in [
            (0x75a3, 0x75a8, 2, 0x75ca, 0x75d7),
            (0x7601, 0x7606, 8, 0x7642, 0x764f),
            (0x7679, 0x767e, 0x20, 0x76ba, 0x76c7)]:
        assert code[test:test+5] == bytes([0xf6, 0x06, 0x49, 0x21, mask])
        assert code[branch] == 0x75 and relative(branch) == destination
        assert relative(write) == 0x78f2
        branches.append(dict(test=f'{test:04x}', mask=mask,
                             branch=f'{branch:04x}',
                             full_buffer_target=f'{destination:04x}',
                             write_call=f'{write:04x}',
                             taken_when_flags_2a=bool(0x2a & mask)))
    assert code[0x496b:0x4977] == bytes.fromhex('802649213f803e49212a75a7')
    assert relative(0x4975) == 0x491e
    assert relative(0x774b) == 0x78f2
    assert code[0x774f] == 0x72 and relative(0x774f) == 0x7729
    accesses = [dict(offset=f'{ip:04x}', instruction=text)
                for ip, text in listing.items() if '[0x2149]' in text]
    report = dict(
        status='bounded direct callers and full-buffer branches verified',
        code_sha256=hashlib.sha256(code).hexdigest(),
        listing_sha256=hashlib.sha256((base/'analysis/listing.asm').read_bytes()).hexdigest(),
        copy_entry='758c', direct_copy_callers=[f'{ip:04x}' for ip in copy_callers],
        streaming_direct_calls=[dict(call=f'{ip:04x}', target=f'{t:04x}')
                                for ip, t in streaming],
        full_buffer_branches=branches, flag_direct_accesses=accesses,
        streaming_write=dict(call='774b', helper='78f2', carry_branch='774f',
                             error_return='7729'),
        findings=[
            'Preflight masks flags with3F and requires exactly2A or branches to491E',
            'Given unchanged flags2A on entry758C, all three full-buffer branches bypass streaming calls',
            'Decoded direct streaming callers remain in the program; the helper checks returned carry'],
        limitations=[
            'Conditional flags premise is not a proof flags remain unchanged across all callees or interrupts',
            'Direct access inventory excludes aliased or computed writes',
            'Only instruction starts in saved listing searched; no global reachability or dead-code claim',
            'No streaming runtime execution established; memory sweep only observed buffered success or preflight failure'])
    args.output.mkdir(exist_ok=False)
    (args.output/'audit.json').write_text(json.dumps(report, indent=2)+'\n')
    (args.output/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
    print('PASS: five streaming direct calls; three full-buffer branches; one copy-entry caller')


if __name__ == '__main__':
    main()
