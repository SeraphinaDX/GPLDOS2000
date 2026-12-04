# SPDX-License-Identifier: GPL-3.0-only
"""Compare bounded deletion/mkdir fault evidence; exclude only live timestamps."""
import argparse
import hashlib
import json
import pathlib


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=pathlib.Path)
    parser.add_argument('output', type=pathlib.Path)
    options = parser.parse_args()
    reports = {
        'delete-fat16-failures.json': (6, ['words', 'fat_links',
            'directory_first_byte', 'disk_sha256', 'probe_sha256']),
        'delete-failure-stages-boundary-one-buffer-trace.json': (3,
            ['words', 'root_entry_hex', 'fat1_target', 'fat2_packed23_hex',
             'data_sector_sha256']),
        'mkdir-failure-stages.json': (4, ['words', 'fat1_cluster3',
            'fat2_packed23_hex', 'probe_sha256']),
    }
    output = {}
    kernel = (options.candidate / 'build/kernel.bin').read_bytes()
    kernel_hash = hashlib.sha256(kernel).hexdigest()
    for name, (count, fields) in reports.items():
        path = options.candidate / 'build' / name
        document = json.loads(path.read_text())
        assert document['kernel_sha256'] == kernel_hash, name
        rows = document['rows']
        assert len(rows) == count * 2, name
        for reference, native in zip(rows[::2], rows[1::2]):
            assert reference['runtime'] == 'PC DOS'
            assert native['runtime'] == 'GPLDOS'
            assert reference['case'] == native['case']
            if 'buffers' in reference:
                assert reference['buffers'] == native['buffers']
            for field in fields:
                assert reference[field] == native[field], (name, reference['case'], field)
            if name.startswith('mkdir'):
                for field, spans in [('root_entry_hex', [(22, 26)]),
                                     ('data_prefix_hex', [(22, 26), (54, 58)])]:
                    a, b = bytearray.fromhex(reference[field]), bytearray.fromhex(native[field])
                    for start, end in spans:
                        a[start:end] = b[start:end] = bytes(end - start)
                    assert a == b, (name, reference['case'], field)
        output[name] = {'pairs': count, 'matched_fields': fields,
                        'timestamp_mask': name.startswith('mkdir'),
                        'report_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    output['kernel_sha256'] = kernel_hash
    options.output.write_text(json.dumps(output, indent=2) + '\n')
    print('PASS: 13 fault pairs within recorded field/timestamp scope')


if __name__ == '__main__':
    main()
