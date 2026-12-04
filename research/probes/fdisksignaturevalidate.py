# SPDX-License-Identifier: GPL-3.0-only
"""Validate unsigned-EBR reporting against supplied FDISK observations."""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    utility_hash = hashlib.sha256((ROOT / 'build/fdisk-ebr-signature-prototype/FDISK.EXE').read_bytes()).hexdigest()
    records = []
    extents = {'f6': [], 'zero': [], 'f7': [], 'one-missing': [],
               'two-first-missing': [(70623, 29169)],
               'two-second-missing': [(49455, 21105)],
               'one': [(49455, 50337)], 'two': [(49455, 21105), (70623, 29169)]}
    for case in ['f6', 'zero', 'f7', 'one-missing', 'two-first-missing', 'two-second-missing',
                 'basic', 'extended', 'cycle', 'outside', 'one', 'two']:
        directory = ROOT / ('build/fdisk-ebr-signature-' + case)
        result = json.loads((directory / 'validation.json').read_text())
        assert result['utility_sha256'] == utility_hash
        for record in result['records']:
            assert record['hard_disk_unchanged']
            assert record['exit_words'][2] == (4 if case in ['cycle', 'outside'] else 0)
        if case in extents:
            for screen in directory.glob('*.txt'):
                text = screen.read_text()
                actual = [(int(a), int(b)) for a, b in re.findall(r'Logical \d+ type [0-9A-F]+: start (\d+), sectors (\d+)', text)]
                assert actual == extents[case], (case, actual)
                if case == 'two-first-missing': assert 'Logical 1 ' in text and 'Logical 2 ' not in text
                assert re.search(r'^\s*1\s+49\s+0\s+100%', text, re.M)
        if case in ['f6', 'zero', 'f7', 'one-missing', 'two-first-missing', 'two-second-missing']:
            reference_dir = ROOT / ('build/fdisk-f6-status-reference' if case == 'f6' else
                                    'build/fdisk-signature-oracles/' + case + '-reference')
            reference = json.loads((reference_dir / 'validation.json').read_text())
            assert reference['records'][0]['exit_words'][2] == 0
            assert all(r['hard_disk_sha256'] == reference['records'][0]['hard_disk_sha256'] for r in result['records'])
            text = (reference_dir / 'custom.txt').read_text()
            if case in ['two-first-missing', 'two-second-missing']:
                assert re.search(r'D:\s+' + ('14' if case == 'two-first-missing' else '10'), text)
            else: assert 'D:' not in text
        records.append(dict(case=case, count=len(result['records'])))
    report = dict(status='passed', utility_sha256=utility_hash, records=records,
                  scope='Unsigned first/later EBR observations, surviving links, valid chains and bounded malformed-chain rejection; no general corrupt-media compatibility claim')
    (ROOT / 'build/fdisk-ebr-signature-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS: ' + str(sum(r['count'] for r in records)) + ' EBR reporting cases')


if __name__ == '__main__': main()
