# SPDX-License-Identifier: GPL-3.0-only
"""Compare complete prompt text cells/attributes and cursor positions."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    for n in ('reference','actual','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(x.read_text()) for x in (a.reference,a.actual)]
    differences=[]
    assert old['probe_com_sha256']==new['probe_com_sha256']
    for before,after in zip(old['snapshots'],new['snapshots'],strict=True):
        for key in ('name','prompt','cwd','cursor','video_hex','autoexec_sha256'):
            if before[key]!=after[key]:
                differences.append(dict(case=before['name'],field=key,
                    expected=before[key] if key!='video_hex' else before['screen'],
                    actual=after[key] if key!='video_hex' else after['screen']))
        if before.get('hook_events',[])!=after.get('hook_events',[]):
            differences.append(dict(case=before['name'],field='hook_events',
                expected=before.get('hook_events',[]),actual=after.get('hook_events',[])))
    report=dict(status='failed' if differences else 'passed',cases=len(old['snapshots']),
        differences=differences,evidence_sha256={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.reference,a.actual)},
        limitations=['Selected primary mode3 page0 prompts with fixed date/time returns',
                     'Locale, alternate devices, external hooks, redirection and error recovery remain open'])
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)


if __name__=='__main__':main()
