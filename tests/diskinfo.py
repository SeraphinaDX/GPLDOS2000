# SPDX-License-Identifier: GPL-3.0-only
"""Compare exact recorded disk-information AX/DX/carry snapshots."""
import argparse,hashlib,json
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    for k in ['reference','actual','output']:p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(f.read_text()) for f in [a.reference,a.actual]]
    differences=[]
    for x,y in zip(old['observations'],new['observations'],strict=True):
        if x!=y:differences.append(dict(expected=x,actual=y))
    for x,y in zip(old['cases'],new['cases'],strict=True):
        for k in ['name','body','output_hex','stderr_hex','exec_status']:
            if x[k]!=y[k]:differences.append(dict(field=k,expected=x[k],actual=y[k]))
    report=dict(status='failed' if differences else 'passed',snapshots=len(old['observations']),differences=differences,
        evidence_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [a.reference,a.actual]},
        limitations=['Recorded local disk open/read/write/seek states only; full drives, failures, SFT metadata and register contract unverified'])
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)

if __name__=='__main__':main()
