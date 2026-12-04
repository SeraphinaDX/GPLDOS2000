# SPDX-License-Identifier: GPL-3.0-only
"""Compare fixed-volume BPB queries on a supplied disposable image."""
import argparse
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'research/probes')]
from reference import Fat12
from voldata import Volume
from boot import boot
from deviceparameters import assembly, STRIDE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--candidate-image', type=pathlib.Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(exist_ok=False)
    cases = [(drive, special, carry) for drive in [3, 4]
             for special in [0, 1] for carry in [False, True]]
    source = assembly(cases=cases)
    (output / 'probe.s').write_text(source)
    before = args.input.read_bytes(); records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-fixed-bpb-') as temp:
        work = pathlib.Path(temp)
        subprocess.run(['as', '--32', '-o', str(work / 'p.o'), str(output / 'probe.s')], check=True)
        subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'),
                        '-o', str(work / 'p.com'), str(work / 'p.o')], check=True)
        probe = (work / 'p.com').read_bytes(); (output / 'probe.com').write_bytes(probe)
        for runtime, path in [('pcdos', ROOT / 'images/pcdos2000/disk01.img'),
                              ('gpldos', args.candidate_image)]:
            original = path.read_bytes(); disk = Fat12(original)
            disk.replace('PGET.COM', probe)
            disk.replace('CONFIG.SYS', b'FILES=40\r\n')
            disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nPGET.COM\r\n')
            image = work / 'a.img'; image.write_bytes(disk.data)
            hard = work / 'c.img'; hard.write_bytes(before)
            boot(image, b'PARAMETERS DONE' if runtime == 'pcdos' else b'A> ',
                 [] if runtime == 'pcdos' else [('pget', b'PARAMETERS DONE')],
                 floppy_writable=True, hard_disk=hard, hard_disk_readonly=False,
                 hard_disk_geometry=(100, 16, 63), startup_timeout=30)
            result = Volume(image.read_bytes()).read_file('PGET.BIN')
            (output / (runtime + '.bin')).write_bytes(result)
            assert len(result) == STRIDE*len(cases)
            rows = []
            for i, (drive, special, carry) in enumerate(cases):
                r = result[i*STRIDE:(i+1)*STRIDE]
                assert r[20:36] == r[-16:] == b'\xcc'*16
                words = struct.unpack_from('<10H', r)
                rows.append(dict(drive=drive, special=special, incoming_carry=carry,
                                 ax=words[0], carry=words[8]&1, critical=words[9],
                                 packet=r[36:68].hex(), bpb=r[43:68].hex()))
            assert hard.read_bytes() == before and path.read_bytes() == original
            records.append(dict(runtime=runtime, source_sha256=hashlib.sha256(original).hexdigest(), rows=rows))
    matches = all(x['bpb'] == y['bpb'] and x['carry'] == y['carry'] and x['critical'] == y['critical']
                  for x, y in zip(records[0]['rows'], records[1]['rows'], strict=True))
    report = dict(status='passed' if matches else 'mismatch', records=records,
                  input_sha256=hashlib.sha256(before).hexdigest(),
                  probe_sha256=hashlib.sha256(probe).hexdigest(),
                  scope='Eight fixed-volume BPB/carry/critical comparisons; filesystem interpretation separate')
    (output / 'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['status'], len(cases), 'fixed BPB comparisons')
    assert matches


if __name__ == '__main__':
    main()
