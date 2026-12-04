# SPDX-License-Identifier: GPL-3.0-only
"""Compare AH6900 defined carry/error and complete caller-buffer contents."""
import argparse,hashlib,json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    for k in ('reference','actual','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(x.read_text()) for x in (a.reference,a.actual)]
    differences=[]
    if old['api_result'].get('service','AH6900')!=new['api_result'].get('service','AH6900'):
        differences.append(dict(field='service'))
    for key in ('signature','carry','error','buffer_hex'):
        if old['api_result'][key]!=new['api_result'][key]:
            differences.append(dict(field=key,expected=old['api_result'][key],actual=new['api_result'][key]))
    for before,after in zip(old['cases'],new['cases'],strict=True):
        for key in ('name','body','stderr_hex','exec_status'):
            if before[key]!=after[key]:differences.append(dict(field=key))
    report=dict(status='failed' if differences else 'passed',differences=differences,
        evidence_sha256={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.reference,a.actual)},
        limitations=['One AH6900 drive1 call with level0; raw success AX excluded',
                     'Other registers, flags beyond carry, extended errors, other drives and buffer boundaries unverified'])
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)


if __name__=='__main__':main()
