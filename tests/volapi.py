# SPDX-License-Identifier: GPL-3.0-only
"""Compare defined volume-search results from direct FCB and handle calls."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    for k in ('reference','actual','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(x.read_text()) for x in (a.reference,a.actual)]
    differences=[]
    for before,after in zip(old['api_results'],new['api_results'],strict=True):
        for key in ('service','path','error','label'):
            if before[key]!=after[key]:differences.append(dict(path=before['path'],field=key,expected=before[key],actual=after[key]))
    for before,after in zip(old['cases'],new['cases'],strict=True):
        for key in ('name','body','stderr_hex','exec_status'):
            if before[key]!=after[key]:differences.append(dict(field=key))
    report=dict(status='failed' if differences else 'passed',calls=len(old['api_results']),differences=differences,
        evidence_sha256={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.reference,a.actual)},
        limitations=['Five successful attribute8 queries from IFDIR; other paths/masks/errors, full DTA and register semantics unverified'])
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)


if __name__=='__main__':main()
