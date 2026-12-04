# SPDX-License-Identifier: GPL-3.0-only
"""Bind raw fixed-FAT12 capture results to semantic native/clone comparisons."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--capture',type=Path,action='append',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();assert not args.output.exists()
    records=[];pairs=0
    for capture in args.capture:
        manifest=capture/'validation.json';m=json.loads(manifest.read_text())
        assert m['status']=='passed'
        grouped={}
        for row in m['records']:
            raw=(capture/(row['case']+'-'+row['runtime']+'-result.bin')).read_bytes()
            assert tuple(row['words'])==struct.unpack('<7H',raw)
            assert row['success'] and row['reboot_verified'] and row['outside_volume_unchanged']
            assert row['words'][2]==0 and not(row['words'][1]&1)
            assert tuple(row['words'][3:])==(row['spc'],row['clusters'],512,row['clusters'])
            fixture=capture/(row['case']+'-input.img')
            assert hashlib.sha256(fixture.read_bytes()).hexdigest()==row['input_sha256']
            start=row.get('physical_start',63)
            offset=49392*512+450 if start==49455 else 450
            partition_type=fixture.read_bytes()[offset]
            assert partition_type in [1,4,6]
            if 'partition_type' in row:
                assert row['partition_type']==partition_type
            grouped.setdefault(row['case'],[]).append(row)
        for case,rows in grouped.items():
            assert len(rows)==2 and {r['runtime'] for r in rows}=={'pcdos','gpldos'}
            a,b=rows
            assert a['defined_content_sha256']==b['defined_content_sha256']
            assert a['observed_fat_bits']==b['observed_fat_bits']
            assert a['input_sha256']==b['input_sha256']
            assert a['words'][3:]==b['words'][3:]
            pairs+=1
        records.append(dict(capture=str(capture),manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                            comparisons=len(grouped),runs=len(m['records'])))
    args.output.write_text(json.dumps(dict(status='passed',records=records,native_clone_pairs=pairs,
        scope='Captured primary FAT12 layouts, FAT-width boundary and native-formatted4085 volume; no general fault/layout claim'),indent=2)+'\n')
    print('PASS:',pairs,'native/clone pairs with raw status, geometry, defined content and reboot evidence')


if __name__=='__main__':main()
