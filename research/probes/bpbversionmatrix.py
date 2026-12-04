# SPDX-License-Identifier: GPL-3.0-only
"""Control only OEM/version bytes and compare native/clone fixed-volume BPBs."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate-image', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(exist_ok=False)
    before = (ROOT / 'build/logical-bpb-oem-gpldo.img').read_bytes()
    versions = [('dos10', b'MSDOS1.0'), ('dos20', b'MSDOS2.0'),
                ('dos30', b'MSDOS3.0'), ('dos31', b'MSDOS3.1'),
                ('ibm100', b'IBM 10.0'), ('dos00', b'MSDOS0.0')]
    records = []
    for name, oem in versions:
        data = bytearray(before); start = 49455*512+3
        data[start:start+8] = oem
        assert data[:start] == before[:start] and data[start+8:] == before[start+8:]
        image = output / (name+'.img'); image.write_bytes(data)
        result = subprocess.run([sys.executable, str(ROOT / 'research/probes/fixedbpbview.py'),
                                 '--input', str(image), '--output', str(output / name),
                                 '--candidate-image', str(args.candidate_image.resolve())])
        capture = output / name / 'manifest.json'
        record = dict(case=name, oem=oem.decode('ascii'), returncode=result.returncode,
                      input_sha256=hashlib.sha256(data).hexdigest())
        if capture.exists():
            report = json.loads(capture.read_text())
            record['capture_sha256'] = hashlib.sha256(capture.read_bytes()).hexdigest()
            record['status'] = report['status']
            record['native_d_bpb'] = report['records'][0]['rows'][4]['bpb']
            record['clone_d_bpb'] = report['records'][1]['rows'][4]['bpb']
        records.append(record)
        (output / 'validation.json').write_text(json.dumps(dict(
            status='failed' if result.returncode else ('passed' if len(records)==len(versions) else 'running'),
            records=records, candidate_image_sha256=hashlib.sha256(args.candidate_image.read_bytes()).hexdigest(),
            scope='OEM/version-controlled fixed BPB queries; volume-access flags and full extended-BPB semantics separate'), indent=2)+'\n')
        print(name, result.returncode, flush=True)
        if result.returncode:
            raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
