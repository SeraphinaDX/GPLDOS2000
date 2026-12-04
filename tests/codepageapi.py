# SPDX-License-Identifier: GPL-3.0-only
"""Compare measured code-page request results and NLS hook call/state tuples."""
import argparse,hashlib,json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    for k in ('reference','actual','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(x.read_text()) for x in (a.reference,a.actual)]
    differences=[]
    for key in ('api_results','hook_results','nls_response'):
        if old.get(key,[] if key=='hook_results' else None)!=new.get(key,[] if key=='hook_results' else None):
            differences.append(dict(field=key,expected=old.get(key),actual=new.get(key)))
    for before,after in zip(old['cases'],new['cases'],strict=True):
        for key in ('name','body','stderr_hex','exec_status'):
            if before[key]!=after[key]:differences.append(dict(field=key))
    report=dict(status='failed' if differences else 'passed',differences=differences,
        evidence_sha256={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.reference,a.actual)},
        limitations=['Six requests per profile and selected authored handler replies only',
                     'Other NLS context fields, real NLSFUNC tables/drivers, complete registers/FLAGS and failure recovery unverified'])
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)


if __name__=='__main__':main()
