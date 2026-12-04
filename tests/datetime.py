# SPDX-License-Identifier: GPL-3.0-only
"""Compare DATE/TIME streams, status and traced public setter arguments."""
import argparse,hashlib,json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    for k in ('reference','actual','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();old,new=[json.loads(x.read_text()) for x in (a.reference,a.actual)]
    differences=[]
    for before,after in zip(old['cases'],new['cases'],strict=True):
        for key in ('name','body','output_hex','stderr_hex','exec_status'):
            if before[key]!=after[key]:differences.append(dict(case=before['name'],field=key,expected=before[key],actual=after[key]))
        if b'fixture-clock-failed' in bytes.fromhex(after['output_hex']):differences.append(dict(case=before['name'],field='clock setup'))
    if old.get('setter_calls')!=new.get('setter_calls'):
        differences.append(dict(field='setter_calls',expected=old.get('setter_calls'),actual=new.get('setter_calls')))
    report=dict(status='failed' if differences else 'passed',cases=len(old['cases']),differences=differences,
        evidence_sha256={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.reference,a.actual)},
        limitations=['Only recorded default-US forms and redirected input profiles, with fixed initial date/time',
                     'Setter arguments observed before delegation; full post-state/locale, EOF and general interactive recovery remain open'])
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'],len(differences),'differences')
    if differences:raise SystemExit(1)


if __name__=='__main__':main()
