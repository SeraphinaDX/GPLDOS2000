# SPDX-License-Identifier: GPL-3.0-only
"""Compare native rename streams, full status and logical disk outcomes."""
import argparse
import hashlib
import json
from pathlib import Path
from boot import ROOT

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--actual',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    reference=ROOT/'build/command-rename-expanded-v2-reference.json'
    expected=json.loads(reference.read_text())
    actual=json.loads(args.actual.read_text())
    for a,b in zip(expected['cases'],actual['cases'],strict=True):
        for key in ['name','body','output_hex','stderr_hex','exec_status']:
            assert a[key]==b[key],(a['name'],key,a[key],b[key])
    for a,b in zip(expected['disk_observations'],actual['disk_observations'],strict=True):
        assert a['group_start']==b['group_start']
        assert a['fat_mirrors_equal'] and b['fat_mirrors_equal']
        for name,old in a['files'].items():
            new=b['files'][name]
            assert old['exists']==new['exists'],(a['group_start'],name,'exists')
            if not old['exists']:continue
            assert old.get('data_sha256')==new.get('data_sha256'),(name,'content')
            for key in ['attributes','size']:
                assert old['entry'][key]==new['entry'][key],(name,key)
            # Host-installed fixtures have fixed metadata; DOS-created files
            # carry the wall clock of the run and may have different clusters.
            if name in expected['fixture_before'] or '/' not in name:
                for key in ['time','date']:
                    assert old['entry'][key]==new['entry'][key],(name,key)
    report=dict(status='passed',cases=len(expected['cases']),runtime=actual['runtime'],
        evidence_sha256={str(path):hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in [reference,args.actual]},
        checks=['exact stdout and stderr','full EXEC status',
                'file existence, content, attributes, size','fixed fixture timestamps','FAT mirrors'],
        limitations=['No complete grammar/device/error recovery claim',
                    'Cluster identity and FAT table identity not compared',
                    'DOS-created file timestamps vary with execution time'])
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print('32 rename cases match native streams/status and logical files')

if __name__=='__main__':main()
