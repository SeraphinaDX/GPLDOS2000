# SPDX-License-Identifier: GPL-3.0-only
"""Compare all256 boot-signature values on both public media-ID query routes."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from commandmatrix import ROOT


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    assert not a.output.exists()
    prefix=a.output.stem
    assert all(c.isalnum() or c in '-_' for c in prefix)
    def check(signature):
        results=[]
        for service,extra in [('AH6900',[]),('IOCTL0866',['--ioctl'])]:
            stem=f'{prefix}-{signature:03}-{service.lower()}'
            reports=[]
            for native in (True,False):
                name=stem+('-native' if native else '-clone')
                command=[sys.executable,str(ROOT/'research/probes/mediaidapireference.py'),
                    '--package',str(a.package.resolve()),'--signature',str(signature),
                    '--stem',name,*extra,*(['--native'] if native else [])]
                run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
                if run.returncode:
                    return [dict(signature=signature,service=service,status='probe failed',
                                 diagnostic=(run.stdout+run.stderr)[-2000:])]
                suffix='reference' if native else 'clone-gpldos'
                path=ROOT/'build'/f'command-{name}-{suffix}.json'
                reports.append(path)
            validation=ROOT/'build'/f'{stem}-validation.json'
            command=[sys.executable,str(ROOT/'tests/mediaidapi.py'),'--reference',str(reports[0]),
                     '--actual',str(reports[1]),'--output',str(validation)]
            run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
            if not validation.exists():
                return [dict(signature=signature,service=service,status='comparator failed',
                             diagnostic=(run.stdout+run.stderr)[-2000:])]
            result=json.loads(validation.read_text())
            native=json.loads(reports[0].read_text())['api_result']
            results.append(dict(signature=signature,service=service,status=result['status'],
                native_carry=native['carry'],native_error=native['error'],
                validation=str(validation.relative_to(ROOT)),validation_sha256=sha(validation)))
        return results
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(check,n) for n in range(256)]
        for i,future in enumerate(as_completed(futures),1):
            rows.extend(future.result())
            if i%8==0:
                print(f'{i}/256 signatures observed; {len(rows)} route comparisons',flush=True)
    rows.sort(key=lambda x:(x['signature'],x['service']))
    passed=len(rows)==512 and all(r['status']=='passed' for r in rows)
    report=dict(status='passed' if passed else 'failed',signatures=256,route_comparisons=len(rows),
        package=str(a.package),image_sha256=sha(a.package/'gpldos-boot.img'),
        native_image_sha256=sha(ROOT/'images/pcdos2000/disk01.img'),results=rows,
        harness_sha256=sha(Path(__file__)),
        limitations=['All signature byte values on one valid FAT12 drive, level0, standard buffer only',
                     'Other drives, malformed BPBs, buffers/aliasing, set subfunctions, full registers/extended errors and critical recovery remain open'])
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'],len(rows),'route comparisons',flush=True)
    if not passed:raise SystemExit(1)


if __name__=='__main__':main()
