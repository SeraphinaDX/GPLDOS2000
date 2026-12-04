# SPDX-License-Identifier: GPL-3.0-only
"""Corroborate COMMAND runtime gateways and retained-code movement."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from commandwhole import runtime_images

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = (ROOT/'COMMAND.COM').read_bytes()
    resident, transient, seeds, layout = runtime_images(args.capture.resolve(), data)
    matches = []
    for entry in layout['resident_edges']:
        assert entry['target_segment'] == layout['resident_cs']
        ip = entry['target_offset']
        prefix = resident[ip:ip+16]
        assert len(prefix) == 16
        positions = []
        offset = data.find(prefix)
        while offset >= 0:
            positions.append(offset)
            offset = data.find(prefix, offset+1)
        assert len(positions) == 1, (ip, positions)
        matches.append(dict(runtime_offset=ip, file_offset=positions[0],
                            initial_com_offset=positions[0]+0x100,
                            prefix_bytes=16))
    deltas = {entry['initial_com_offset']-entry['runtime_offset'] for entry in matches}
    assert len(deltas) == 1
    delta = deltas.pop()
    start = min(entry['runtime_offset'] for entry in matches)
    end = layout['resident_allocation_bytes']
    source_start = start+delta-0x100
    source_end = source_start+end-start
    assert data[source_start:source_end] == resident[start:end]
    report = dict(status='COMMAND runtime segments, allocation and retained block identity verified',
                  source_sha256=hashlib.sha256(data).hexdigest(), runtime_layout=layout,
                  gateway_source_matches=matches,
                  retained_block=dict(file_start=source_start, file_end_exclusive=source_end,
                                      initial_com_start=source_start+0x100,
                                      runtime_start=start, runtime_end_exclusive=end,
                                      bytes=end-start, offset_shift=delta, exact_identity=True),
                  tool_versions={name:subprocess.check_output(command,text=True).splitlines()[0]
                                 for name,command in [('gdb',['gdb','--version']),
                                                      ('qemu',['qemu-system-i386','--version'])]},
                  limitations=[
                      'Exact byte identity establishes the source correspondence, not every copy instruction or every possible layout.',
                      'Snapshot pointer edges can change; only explicit CS-qualified sites are assigned candidate targets.',
                      'DS-qualified pointers and all alternate shell/HMA/reload configurations remain open.',
                      'Some copied code still contains conditional branches into discarded initialization space; reachability and flag invariants require review.',
                      'Original-file and runtime decompilation totals overlap and must not be added.'])
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])
    print(json.dumps(report['retained_block'],indent=2))


if __name__ == '__main__':
    main()
