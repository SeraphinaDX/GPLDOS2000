# SPDX-License-Identifier: GPL-3.0-only
"""Compare AH60 carry/errors, destination bytes and preserved SI/DI."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    for key in ('reference','actual','output'):
        p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args()
    old,new=[json.loads(x.read_text()) for x in (a.reference,a.actual)]
    differences=[]
    assert old['cwd']==new['cwd']
    for key in ('probe_com_sha256','alias'):
        if key in old and key in new and old[key]!=new[key]:
            differences.append(dict(field=key,expected=old[key],actual=new[key]))
    for before,after in zip(old['api_results'],new['api_results'],strict=True):
        keys=['path','carry','buffer_hex','si','di']
        if before['carry']: keys.append('ax')
        for key in keys:
            if before[key]!=after[key]:
                differences.append(dict(path=before['path'],field=key,
                                        expected=before[key],actual=after[key]))
    for before,after in zip(old['cases'],new['cases'],strict=True):
        for key in ('name','body','stderr_hex','exec_status'):
            if before[key]!=after[key]: differences.append(dict(field=key))
    result=dict(status='failed' if differences else 'passed',calls=len(old['api_results']),
                differences=differences,evidence_sha256={str(x):hashlib.sha256(x.read_bytes()).hexdigest()
                    for x in (a.reference,a.actual)},
                limitations=['Recorded AL0 paths only; raw success AX excluded',
                             'Other registers, extended errors, DBCS and complete redirector behavior open'])
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(result['status'],len(differences),'differences')
    if differences: raise SystemExit(1)


if __name__=='__main__': main()
