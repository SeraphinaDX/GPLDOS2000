# SPDX-License-Identifier: GPL-3.0-only
"""Check native/clone FORMAT prompts, exit status and complete disk mutations."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from voldata import Volume


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists()
    records = []
    semantic = {}
    for family in ['fallback', 'label']:
        for implementation, runtime in [('native', 'pcdos'), ('clone', 'pcdos'), ('clone', 'gpldos')]:
            for answer in ['no', 'yes']:
                if family == 'fallback':
                    name = ('native-format-quick-unformatted-' + answer + '-exit'
                            if implementation == 'native' else
                            'format-fixed-v4-quick-unformatted-' + answer + '-' + runtime)
                else:
                    name = 'format-label-v4-' + implementation + '-' + answer + '-' + runtime
                capture = ROOT / 'build' / name
                manifest = capture / 'manifest.json'
                m = json.loads(manifest.read_text())
                before = Path(m['hard_source']).read_bytes()
                after = (capture / 'disk-after.img').read_bytes()
                assert sha(before) == m['disk_before_sha256']
                assert sha(after) == m['disk_after_sha256']
                floppy = Volume((capture / 'floppy-after.img').read_bytes())
                result = floppy.read_file('FRES.BIN')
                status = struct.unpack('<3H', result)[2]
                assert status == (5 if answer == 'no' else 0), (name, status)
                # Both the initial prompt and the typed letter precede Enter:
                # no writes may be committed at either point.
                first = m['screens'][:2]
                assert len(first) == 2
                assert all(s['disk_sha256'] == sha(before) for s in first), name
                entry = None
                if answer == 'no':
                    assert after == before, name
                    shape = dict(exit_code=status, unchanged=True)
                else:
                    start = 49455 * 512
                    boot = after[start:start+512]
                    total = struct.unpack_from('<H', boot, 19)[0]
                    fats = struct.unpack_from('<H', boot, 22)[0]
                    assert (total, fats) == ((50337, 50) if family == 'fallback' else (49152, 48))
                    roots = struct.unpack_from('<H', boot, 17)[0]
                    assert roots == 512 and boot[13] == 4 and boot[16] == 2
                    assert struct.unpack_from('<H', boot, 11)[0] == 512
                    assert struct.unpack_from('<I', boot, 28)[0] == 63
                    assert boot[510:512] == b'\x55\xaa'
                    assert boot[3:11] == (b'IBM  7.0' if implementation == 'native' else b'GPLDO5.0')
                    end = start + total * 512
                    v = after[start:end]
                    fat = v[512:(1+fats)*512]
                    assert fat == v[(1+fats)*512:(1+2*fats)*512]
                    assert fat[:4] == b'\xf8\xff\xff\xff' and not any(fat[4:])
                    root = v[(1+2*fats)*512:(1+2*fats+32)*512]
                    if family == 'fallback':
                        assert not any(root) and boot[43:54] == b'NO NAME    '
                    else:
                        entry = root[:32]
                        assert entry[:11] == boot[43:54] == b'DIAGVOL    '
                        assert entry[11] == 0x28 and not any(entry[12:22])
                        assert not any(entry[26:]) and not any(root[32:])
                        time, date = struct.unpack_from('<HH', entry, 22)
                        datetime.datetime(1980 + (date >> 9), (date >> 5) & 15, date & 31,
                                          time >> 11, (time >> 5) & 63, (time & 31) * 2)
                    data_start = 1 + 2*fats + 32
                    assert before[:start] == after[:start] and before[end:] == after[end:]
                    assert before[start+data_start*512:end] == after[start+data_start*512:end]
                    shape = dict(exit_code=status, total=total, fats=fats, roots=roots,
                                 sectors_per_cluster=boot[13], hidden=63,
                                 fat_sha256=sha(fat), label=family == 'label')
                key = (family, answer)
                if key in semantic:
                    assert semantic[key] == shape, (name, semantic[key], shape)
                else:
                    semantic[key] = shape
                records.append(dict(capture=str(capture.relative_to(ROOT)), runtime=runtime,
                                    implementation=implementation, family=family, answer=answer,
                                    exit_code=status, no_writes_before_enter=True,
                                    source_preserved=True, disk_unchanged=after == before,
                                    metadata_only_mutations=answer == 'yes',
                                    label_entry_hex=entry.hex() if entry else None,
                                    manifest_sha256=sha(manifest.read_bytes()),
                                    launcher_sha256=sha(floppy.read_file('RUNFMT.COM'))))
    args.output.write_text(json.dumps(dict(status='passed', records=records,
        scope='12 fixed logical-volume prompt/fallback/label captures; no broader layout or fault claim'),
        indent=2)+'\n')
    print('PASS:12 native/clone prompt cases, exit codes, Enter boundary, FATs, labels and disk mutation bounds')


if __name__ == '__main__':
    main()
