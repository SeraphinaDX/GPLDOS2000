# SPDX-License-Identifier: GPL-3.0-only
"""Compare AH58 registers and allocation outcomes, retaining raw segments."""
import argparse,hashlib,json
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    for k in ['reference','actual','output']:p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(f.read_text()) for f in [a.reference,a.actual]]
    differences=[];segments=[]
    for x,y in zip(old['observations'],new['observations'],strict=True):
        u,v=x.copy(),y.copy()
        if x['stage']==2 and not x['carry'] and not y['carry']:
            segments.append(dict(policy=x['policy'],native=x['ax'],clone=y['ax']))
            u['ax']='conventional' if 0x100<=x['ax']<0xa000 else 'other'
            v['ax']='conventional' if 0x100<=y['ax']<0xa000 else 'other'
        if u!=v:differences.append(dict(expected=x,actual=y))
    for x,y in zip(old['cases'],new['cases'],strict=True):
        for k in ['name','body','output_hex','stderr_hex','exec_status']:
            if x[k]!=y[k]:differences.append(dict(field=k,expected=x[k],actual=y[k]))
    report=dict(status='failed' if differences else 'passed',snapshots=len(old['observations']),differences=differences,
        allocation_segments=segments,evidence_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [a.reference,a.actual]},
        limitations=['Allocated segments classified by memory region because kernel/process footprints differ; full MCB/address equivalence unverified',
                     'No UMB provider; only recorded policy/register/allocation outcomes; complete placement checked separately by hole fixtures'])
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)

if __name__=='__main__':main()
