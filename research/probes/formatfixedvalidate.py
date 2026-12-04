# SPDX-License-Identifier: GPL-3.0-only
"""Validate captured fixed-volume FORMAT structure and exact mutation bounds.

Inputs are disposable captures, never supplied runtime artifacts.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--start', type=int, default=49455,
                        help='Physical start of the selected disposable volume')
    args = parser.parse_args()
    assert not args.output.exists()
    records = []
    for capture in args.capture:
        manifest = capture / 'manifest.json'
        m = json.loads(manifest.read_text())
        assert m['status'] == 'observed' and m['exit_words'][2] == 0, m
        before = Path(m['input_path']).read_bytes()
        assert hashlib.sha256(before).hexdigest() == m['input_sha256']
        after = (capture / 'logical-formatted.img').read_bytes()
        assert hashlib.sha256(after).hexdigest() == m['output_sha256']
        start = args.start * 512
        boot = after[start:start + 512]
        total = struct.unpack_from('<H', boot, 19)[0]
        fats = struct.unpack_from('<H', boot, 22)[0]
        roots = struct.unpack_from('<H', boot, 17)[0]
        spc = boot[13]
        assert (total, fats) in [(49152, 48), (50337, 50)]
        assert boot[3:11] == b'GPLDO5.0'
        assert struct.unpack_from('<H', boot, 510)[0] == 0xaa55
        assert struct.unpack_from('<H', boot, 11)[0] == 512
        assert spc == 4 and roots == 512 and boot[16] == 2
        assert struct.unpack_from('<I', boot, 28)[0] == 63
        end = start + total * 512
        v = after[start:end]
        fat = v[512:(1 + fats) * 512]
        other = v[(1 + fats) * 512:(1 + 2 * fats) * 512]
        assert fat == other and fat[:4] == b'\xf8\xff\xff\xff' and not any(fat[4:])
        data_start = 1 + 2 * fats + (roots + 15) // 16
        assert not any(v[(1 + 2 * fats) * 512:data_start * 512])
        assert before[:start] == after[:start] and before[end:] == after[end:]
        assert before[start + data_start * 512:end] == after[start + data_start * 512:end]
        changed = [i for i in range(len(before) // 512)
                   if before[i * 512:(i + 1) * 512] != after[i * 512:(i + 1) * 512]]
        assert all(args.start <= i < args.start + data_start for i in changed)
        records.append(dict(capture=str(capture), runtime=m['runtime'],
                            physical_start=args.start,
                            total_sectors=total, fat_sectors=fats, data_start=data_start,
                            changed_sectors=changed, fat_mirrors_equal=True,
                            all_clusters_free=True, no_root_label=True,
                            outside_metadata_unchanged=True,
                            manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest()))
    args.output.write_text(json.dumps(dict(status='passed', records=records,
        scope='Two bounded FAT16 logical fixtures with AUTOTEST; not full FORMAT acceptance'), indent=2) + '\n')
    print('PASS: captured FORMAT structures and exact metadata mutation bounds')


if __name__ == '__main__':
    main()
