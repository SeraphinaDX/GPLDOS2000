# SPDX-License-Identifier: GPL-3.0-only
"""Compare retained ERASE cases, visible errors and logical disk mutations."""
import argparse
import hashlib
import json
from pathlib import Path
from boot import ROOT

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--stem',default='erase-candidate-v2')
    parser.add_argument('--gpldos',action='store_true');parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();hashes={};total=0
    def read(name):
        path=ROOT/'build'/name;data=path.read_bytes();hashes[name]=hashlib.sha256(data).hexdigest();return json.loads(data)
    groups=[('erase-initial-v2',''),('erase-prompts','-prompts'),('erase-prompts-trailing','-trailing'),('erase-prompt-positions','-positions')]
    for native_name,suffix in groups:
        expected=read(f'command-{native_name}-reference.json')
        runtime='clone-gpldos' if args.gpldos else 'clone-native'
        actual=read(f'command-{args.stem}{suffix}-{runtime}.json')
        for a,b in zip(expected['cases'],actual['cases'],strict=True):
            for key in ['name','body','output_hex','exec_status']:
                assert a[key]==b[key],(native_name,a['name'],key,a[key],b[key])
            if not args.gpldos:assert a['screen']==b['screen'],(native_name,a['name'],'VGA')
            else:
                for message in ['File not found','Access denied','Path not found','Invalid switch -',
                                'Required parameter missing','Parameter format not correct -','Too many parameters -']:
                    assert a['screen'].count(message)==b['screen'].count(message),(native_name,a['name'],message)
            total+=1
        for a,b in zip(expected['disk_observations'],actual['disk_observations'],strict=True):
            assert a['fat_mirrors_equal'] and b['fat_mirrors_equal']
            for name,old in a['files'].items():
                new=b['files'][name];assert old['exists']==new['exists'],(native_name,name,old,new)
                if old['exists']:
                    assert old['data_sha256']==new['data_sha256'],(native_name,name,'content')
                    for key in ['attributes','size','time','date']:
                        assert old['entry'][key]==new['entry'][key],(native_name,name,key)
    report=dict(status=f'{total} ERASE cases match native output/status and file outcomes',
        runtime='GPL-DOS' if args.gpldos else 'PC DOS',native_vga_equal=not args.gpldos,
        error_message_counts_equal=True,evidence_sha256=hashes,
        limitations=['Logical file outcomes, not mutation timing or exact cluster reuse',
            'Real keyboard, EOF, cancellation, mixed attributes and critical failure recovery remain open'])
    args.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])

if __name__=='__main__':main()
