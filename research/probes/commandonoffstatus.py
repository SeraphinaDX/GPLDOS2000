# SPDX-License-Identifier: GPL-3.0-only
"""Measure full child return words for researched BREAK/VERIFY paths."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'))
from commandmatrix import run

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--package',type=Path,default=ROOT/'build/candidates/command-onoff-v4')
    parser.add_argument('--stem',default='onoff-status-v4');args=parser.parse_args()
    package=args.package.resolve();stem=args.stem
    cases=[dict(name=command.lower()+'-'+name,body='ERR7.COM\r\n'+command+argument)
           for command in ['BREAK','VERIFY']
           for name,argument in [('query',''),('set',' ON'),('invalid',' ON extra'),('help',' /?')]]
    native=run(cases,stem)
    clone=run(cases,stem,clone=True,target_path=package/'COMMAND.COM')
    gpl=run(cases,stem,clone=True,runtime='GPL-DOS',target_path=package/'COMMAND.COM',image_path=package/'gpldos-boot.img')
    for expected,a,b in zip(native['cases'],clone['cases'],gpl['cases'],strict=True):
        for key in ['name','body','output_hex','exec_status']:
            assert expected[key]==a[key]==b[key],(expected['name'],key,expected[key],a[key],b[key])
        assert expected['exec_status']==7
        if 'invalid' in expected['name']:
            assert expected['output_hex']==''
            assert all('Must specify ON or OFF' in row['screen'] for row in [expected,a,b])
    report=dict(status='eight BREAK/VERIFY child outputs and full AX4D return words match on both runtimes',
        command_sha256=hashlib.sha256((package/'COMMAND.COM').read_bytes()).hexdigest(),
        cases=len(cases),return_words=sorted({r['exec_status'] for r in native['cases']}),
        reports=[f'build/command-{stem}-{suffix}.json' for suffix in ['reference','clone-native','clone-gpldos']],
        limitations=['Prior status7 only; other initial status words and all parser paths remain open',
            'VGA screens retained but not asserted equal because startup/console histories differ',
            'Not a full shell or kernel compatibility claim'])
    (ROOT/f'build/command-{stem}-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])

if __name__=='__main__':main()
