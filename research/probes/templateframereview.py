# SPDX-License-Identifier: GPL-3.0-only
"""Check saved template coverage and distinguish a frame transfer from an INT ID."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def main():
    evidence = {}
    def read(path):
        data = (ROOT / path).read_bytes()
        evidence[path] = hashlib.sha256(data).hexdigest()
        return data
    def gaps(path):
        rows = csv.DictReader(read(path).decode().splitlines())
        def linear(value):
            segment, offset = value.split(':')
            return int(segment, 16) * 16 + int(offset, 16)
        result = set()
        for row in rows:
            lo, hi = linear(row['start']), linear(row['end'])
            assert hi - lo + 1 == int(row['bytes'])
            result.update(range(lo, hi + 1))
        return result
    old = gaps('build/pcdos-template-eight-gateways-v1/analysis/unclassified-ranges.csv')
    new = gaps('build/pcdos-template-frame-candidate-v1/analysis/unclassified-ranges.csv')
    added, lost = old - new, new - old
    assert len(added) == 36 and not lost
    assert added == {0xee0 + i for i in (*range(0x1116, 0x112e), *range(0x1157, 0x1163))}
    kernel = read('IBMDOS.COM')
    template = read('build/pcdos-template-frame-candidate-v1/template.bin')
    transfer = kernel[0x9c9f-0x3d60:0x9cb9-0x3d60]
    assert transfer.hex() == '1e2e8e1e673d800e860004891663008cd81f50b81611508cc0cb'
    service = kernel[0x68ec-0x3d60:0x68f1-0x3d60]
    assert service.hex() == 'b81611cd2f'
    assert template[0x1116:0x1119].hex() == 'e83e00'
    report = dict(status='saved coverage and conditional frame-transfer bytes verified',
                  added_body_bytes=len(added), lost_prior_body_bytes=len(lost),
                  evidence_sha256=evidence,
                  conditional_transfer=dict(start_offset=0x9c9f, end_exclusive=0x9cb9,
                      payload_hex=transfer.hex(), target_offset=0x1116,
                      segment_source='CS:[3D67], loaded through DS and AX; PUSH AX then PUSH 1116 then RETF'),
                  unrelated_service=dict(offset=0x68ec, payload_hex=service.hex(), meaning='AX=1116 for INT 2F; not a code pointer'),
                  limitations=['Conditional static transfer is not an observed invocation',
                      'Target segment value and branch prerequisites require native verification',
                      'Saved pseudocode flattens segmented pointers and has unresolved stack tracking',
                      'No additional bytes integrated into the recovery audit'])
    (ROOT/'build/pcdos-template-frame-reference-review.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['status'])

if __name__ == '__main__':
    main()
