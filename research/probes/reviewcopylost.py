# SPDX-License-Identifier: GPL-3.0-only
"""Verify native COPY lost-buffer checkpoint identities and retain state."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--capture', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    manifest = json.loads((a.capture / 'manifest.json').read_text())
    assert manifest['status'] == 'all declared boot checkpoints captured'
    rows = []
    for checkpoint in manifest['checkpoints'][2:]:
        memory = (a.capture / checkpoint['name'] / 'ram.bin').read_bytes()
        assert hashlib.sha256(memory).hexdigest() == checkpoint['ram_sha256']
        r = checkpoint['registers']
        assert r['cs'] == checkpoint['cs'] == r['ds'] == 0x9538
        assert r['eip'] & 65535 == checkpoint['ip']
        physical = r['cs'] * 16 + checkpoint['ip']
        prefix = bytes.fromhex(checkpoint['prefix_hex'])
        assert memory[physical:physical + len(prefix)] == prefix
        base = r['ds'] * 16

        def word(offset):
            return struct.unpack_from('<H', memory, base + offset)[0]

        def string(offset):
            return memory[base + offset:base + offset + 128].split(b'\0')[0].decode('ascii')

        rows.append(dict(name=checkpoint['name'], ip=checkpoint['ip'],
                         pending_bytes=word(0x9ebb), flush_count=word(0xa13b),
                         lost_flag=memory[base + 0xa13d], inplace_flag=memory[base + 0xa139],
                         canonical_source=string(0x9bc8), destination=string(0xa022),
                         stack_words=list(struct.unpack_from('<8H', memory,
                             r['ss'] * 16 + (r['esp'] & 65535)))))
    report = dict(status='captured identities and hashes verified', checkpoints=rows,
                  manifest_sha256=hashlib.sha256((a.capture / 'manifest.json').read_bytes()).hexdigest(),
                  limitations=['One primary-shell default ASCII input',
                               'Field interpretation uses retained assembly; not complete helper ABI proof'])
    a.output.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(rows))


if __name__ == '__main__':
    main()
