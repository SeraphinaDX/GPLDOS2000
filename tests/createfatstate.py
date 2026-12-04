# SPDX-License-Identifier: GPL-3.0-only
"""Compare creation fault API outcomes and ownership of the original chain."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from voldata import Volume


def inspect(before_path, after_path):
    before, after = Volume(before_path.read_bytes()), Volume(after_path.read_bytes())
    assert before.bits == after.bits == 12
    chain = list(before.chain(before.lookup('CRFAULT.DAT')['cluster']))
    owners = set(after.chain(after.lookup('STATUS.BIN')['cluster']))
    copies = []
    for copy in range(after.fats):
        values = []
        for cluster in chain:
            offset = (after.reserved + copy * after.fat_sectors) * after.bps + cluster * 3 // 2
            raw = struct.unpack_from('<H', after.data, offset)[0]
            value = raw >> 4 if cluster & 1 else raw & 0xfff
            values.append('old:' + str(chain.index(value)) if value in chain else
                          'free' if value == 0 else 'eof' if value >= 0xff8 else 'other')
        copies.append(values)
    entry = after.lookup('CRFAULT.DAT')
    return dict(original_chain_length=len(chain), copies=copies,
                status_owns_old=[i for i, cluster in enumerate(chain) if cluster in owners],
                created_size=entry['size'], created_cluster_zero=entry['cluster'] == 0,
                mirrors_equal=after.mirrors_equal())


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--snapshots', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    data = json.loads(a.report.read_text())
    differences, states, evidence = [], {}, [a.report]
    for field in ('api_ax', 'api_cf', 'extended_ax', 'extended_bx', 'extended_ch',
                  'critical_calls', 'critical_ax', 'critical_di', 'callback_extended', 'callback_busy_word'):
        if data['reference'][field] != data['native'][field]:
            differences.append(dict(field=field, expected=data['reference'][field], actual=data['native'][field]))
    for field in ('sha256', 'size', 'changed_bytes', 'created_metadata', 'created_bytes', 'created_sha256'):
        old, new = data['final_files']['reference'][field], data['final_files']['native'][field]
        if old != new:
            differences.append(dict(field='final_files:' + field, expected=old, actual=new))
    for runtime in ('reference', 'native'):
        before, after = [a.snapshots / f'{stage}-{runtime}.img' for stage in ('before', 'observed')]
        evidence.extend([before, after])
        states[runtime] = inspect(before, after)
    for field in states['reference']:
        if states['reference'][field] != states['native'][field]:
            differences.append(dict(field=field, expected=states['reference'][field], actual=states['native'][field]))
    result = dict(status='failed' if differences else 'passed', differences=differences, states=states,
                  evidence_sha256={str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in evidence},
                  limitations=['FAT12 only; normalized original-chain positions and STATUS ownership',
                               'Absolute allocation, timestamps, undefined registers and later unrelated operations excluded'])
    a.output.write_text(json.dumps(result, indent=2) + '\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
