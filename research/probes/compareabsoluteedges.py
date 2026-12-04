# SPDX-License-Identifier: GPL-3.0-only
"""Compare absolute-I/O data/stack/carry while retaining other flag differences."""
import hashlib
import json
import pathlib
import sys


def main():
    reference, candidate, output = (pathlib.Path(p).resolve() for p in sys.argv[1:4])
    a, b = (json.loads(p.read_text()) for p in [reference, candidate])
    assert len(a['records']) == len(b['records']) == 13
    differences = []
    for expected, actual in zip(a['records'], b['records']):
        assert expected.keys() == actual.keys()
        for key in expected:
            if key != 'flags':
                assert expected[key] == actual[key], (key, expected, actual)
        assert expected['flags'] & 1 == actual['flags'] & 1
        if expected['flags'] != actual['flags']:
            differences.append({'packet': actual['packet'], 'write': actual['write'],
                                'offset': actual['offset'], 'count': actual['count'],
                                'reference_flags': expected['flags'], 'candidate_flags': actual['flags']})
    record = {'status': '13 profiles match for data, media, stack and carry',
              'kernel_sha256': b['kernel_sha256'], 'other_flag_differences': differences,
              'inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [reference, candidate]},
              'scope': 'Non-carry returned flags differ and are not declared compatible; all other recorded fields compare exactly.'}
    output.write_text(json.dumps(record, indent=2) + '\n')
    print(record['status'])


if __name__ == '__main__':
    main()
