# SPDX-License-Identifier: GPL-3.0-only
"""Compare native/original FORMAT partition-type updates on disposable images."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]


def sha(data):return hashlib.sha256(data).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True)
    p.add_argument('--utility',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();args.output.mkdir(exist_ok=False)
    small=(ROOT/'build/fixed-fat12-v5-validation/3m-spc2-input.img').read_bytes()
    cases=[]
    def add(name,data,start,origin,letter,wanted):
        path=args.output/(name+'-input.img');path.write_bytes(data)
        cases.append(dict(name=name,input=str(path),start=start,origin=origin,letter=letter,wanted=wanted))
    add('primary-fat16', (ROOT/'build/format-primary-existing-input.img').read_bytes(),63,0,'C',4)
    data=bytearray((ROOT/'build/native-format-input-hidden63.img').read_bytes());data[49392*512+450]=6
    add('logical-fat16',bytes(data),49455,49392,'D',4)
    data=bytearray((ROOT/'build/logical-fat12-v5-validation/3m-spc2-input.img').read_bytes());data[49392*512+450]=4
    add('logical-fat12',bytes(data),49455,49392,'D',1)
    add('primary4085',(ROOT/'build/fixed-fat-boundary-v1-corrected-fixtures/4085-fat16-input.img').read_bytes(),63,0,'C',1)
    for name,start,extent in [('cross64k',60000,5985),('hidden64k',70000,5985),('extent64k',63,70000)]:
        data=bytearray(small);volume=bytearray(small[63*512:(63+5985)*512])
        struct.pack_into('<I',volume,28,start)
        data[start*512:(start+5985)*512]=volume
        entry=bytearray(data[446:462]);entry[4]=4
        struct.pack_into('<II',entry,8,start,extent)
        for base,lba in [(1,start),(5,start+extent-1)]:
            cylinder,rem=divmod(lba,1008);head,sector=divmod(rem,63)
            entry[base:base+3]=bytes([head,(sector+1)|((cylinder>>2)&0xc0),cylinder&255])
        data[446:462]=entry;data[462:510]=bytes(48)
        add(name,bytes(data),start,0,'C',6)
    (args.output/'inputs.json').write_text(json.dumps(cases,indent=2)+'\n')
    records=[];failed=False
    for case in cases:
        captures=[]
        for runtime,utility in [('pcdos',ROOT/'DOS/FORMAT.COM'),('pcdos',args.utility),('gpldos',args.utility)]:
            kind='native' if utility==ROOT/'DOS/FORMAT.COM' else 'original-'+runtime
            output=args.output/(case['name']+'-'+kind)
            command=[sys.executable,str(ROOT/'research/probes/formatlogicallabelreference.py'),
                     '--input',case['input'],'--output',str(output),'--utility',str(utility),
                     '--runtime',runtime,'--exec-fcbs','--tail',' '+case['letter']+': /Q /U /AUTOTEST']
            if runtime=='gpldos':command+=['--image',str(args.image)]
            with (args.output/(case['name']+'-'+kind+'.log')).open('x') as log:
                rc=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT).returncode
            captures.append((kind,output,rc))
        try:
            shapes=[];before=Path(case['input']).read_bytes()
            for kind,output,rc in captures:
                manifest=output/'manifest.json';m=json.loads(manifest.read_text())
                assert rc==0 and m['status']=='observed' and m['exit_words'][2]==0,(kind,m)
                after=(output/'logical-formatted.img').read_bytes()
                start=case['start']*512;origin=case['origin']*512
                boot=after[start:start+512]
                total=struct.unpack_from('<H',boot,19)[0] or struct.unpack_from('<I',boot,32)[0]
                fats=struct.unpack_from('<H',boot,22)[0];roots=struct.unpack_from('<H',boot,17)[0]
                data_start=1+2*fats+(roots+15)//16
                end=start+total*512
                assert after[origin+450]==case['wanted'],(kind,after[origin+450],case['wanted'])
                expected_outside=bytearray(before);expected_outside[origin+450]=case['wanted']
                assert after[:start]==expected_outside[:start] and after[end:]==expected_outside[end:]
                assert after[start+data_start*512:end]==before[start+data_start*512:end]
                volume=after[start:end]
                fat=volume[512:(1+fats)*512]
                assert fat==volume[(1+fats)*512:(1+2*fats)*512]
                assert not any(volume[(1+2*fats)*512:data_start*512])
                shape=(boot[11:36],boot[43:62],volume[512:data_start*512],after[origin:origin+512])
                shapes.append(shape)
                assert Path(case['input']).read_bytes()==before
            assert shapes[0]==shapes[1]==shapes[2],case['name']
            records.append(dict(case=case['name'],status='passed',new_type=case['wanted'],
                physical_start=case['start'],origin=case['origin'],
                only_partition_type_outside_selected_metadata_changes=True,
                input_sha256=sha(before),manifests={kind:sha((out/'manifest.json').read_bytes()) for kind,out,_ in captures}))
            print('PASS:',case['name'],flush=True)
        except Exception as error:
            failed=True;records.append(dict(case=case['name'],status='failed',error=repr(error)))
            print('FAIL:',case['name'],repr(error),flush=True)
        (args.output/'validation.json').write_text(json.dumps(dict(status='running',records=records),indent=2)+'\n')
    (args.output/'validation.json').write_text(json.dumps(dict(status='failed' if failed else 'passed',
        records=records,utility_sha256=sha(args.utility.read_bytes()),
        scope='Seven primary/logical partition-type cases: native FORMAT vs original utility under native/candidate DOS; full metadata and outside-volume mutations checked; failures/commit timing separate'),indent=2)+'\n')
    if failed:raise SystemExit(1)


if __name__=='__main__':main()
