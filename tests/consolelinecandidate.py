# SPDX-License-Identifier: GPL-3.0-only
"""Check buffered-input changes against existing and new native API records."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from boot import ROOT
from consoleline import run

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    references=[ROOT/'build/consoleline-results.json',ROOT/'build/consoleline-crlf-observations-v1.json']
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-line-candidate-') as temporary:
        for path in references:
            for reference in json.loads(path.read_text()):
                if reference['runtime']!='PC DOS':continue
                actual=run(True,Path(temporary),bytes.fromhex(reference['input_hex']),reference['maximum'],
                    reference['incoming_carry'],source_image=args.package.resolve()/'gpldos-boot.img',flush=reference.get('flush',False))
                for key in ['probe_sha256','result_hex','echo_hex']:
                    assert actual[key]==reference[key],(reference['input_hex'],reference.get('flush'),key,reference[key],actual[key])
                rows.append(actual)
                if len(rows)%8==0:print('Matched buffered-input cases',len(rows),flush=True)
    assert len(rows)==32
    args.output.write_text(json.dumps(dict(status='32 native buffered-input cases matched',cases=rows,
        reference_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in references},
        limitations=['Sampled redirected input; full editor recall, real-keyboard and cancellation behavior remain open']),indent=2)+'\n')

if __name__=='__main__':main()
