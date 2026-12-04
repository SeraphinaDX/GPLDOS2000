# SPDX-License-Identifier: GPL-3.0-only
"""Retain all device rename mismatches instead of stopping at the first."""
import argparse
import hashlib
import json
from pathlib import Path
from boot import ROOT

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--reference',type=Path,default=ROOT/'build/command-rename-devices-v1-reference.json')
    p.add_argument('--actual',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    reference=args.reference
    expected=json.loads(reference.read_text())
    actual=json.loads(args.actual.read_text())
    differences=[]
    for a,b in zip(expected['cases'],actual['cases'],strict=True):
        for key in ['name','body','output_hex','stderr_hex','exec_status']:
            if a[key]!=b[key]:
                differences.append(dict(case=a['name'],field=key,expected=a[key],actual=b[key]))
    for a,b in zip(expected['disk_observations'],actual['disk_observations'],strict=True):
        assert a['group_start']==b['group_start']
        assert a['fat_mirrors_equal'] and b['fat_mirrors_equal']
        for name,old in a['files'].items():
            new=b['files'][name]
            fields=['exists','data_sha256']
            for key in fields:
                if old.get(key)!=new.get(key):
                    differences.append(dict(group_start=a['group_start'],file=name,
                        field=key,expected=old.get(key),actual=new.get(key)))
            if old['exists'] and new['exists']:
                for key in ['attributes','size','time','date']:
                    if old['entry'][key]!=new['entry'][key]:
                        differences.append(dict(group_start=a['group_start'],file=name,
                            field=key,expected=old['entry'][key],actual=new['entry'][key]))
    report=dict(status='failed' if differences else 'passed',cases=len(expected['cases']),
        differences=differences,evidence_sha256={str(path):hashlib.sha256(path.read_bytes()).hexdigest()
                                               for path in [reference,args.actual]},
        limitations=['Minimal boot profile only; no custom driver or critical recovery',
                     'Allocation identity not compared'])
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'],len(differences),'differences retained')
    if differences:raise SystemExit(1)

if __name__=='__main__':main()
