# SPDX-License-Identifier: GPL-3.0-only
"""Run a broad FORMAT decompilation pass with explicit coverage limitations."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import struct

ROOT=Path(__file__).resolve().parents[2]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--extra-seeds',type=Path);p.add_argument('--split-segments',action='store_true');p.add_argument('--processor',default='x86:LE:16:Real Mode');p.add_argument('--exit-sites',type=Path);args=p.parse_args()
    out=args.output.resolve();out.mkdir(exist_ok=False)
    prior=ROOT/'build/pcdos-diskutils-analysis/format/inner-capture'
    m=json.loads((prior/'manifest.json').read_text());ram=prior/'ram.bin'
    assert sha(ram)==m['ram_sha256'] and sha(ROOT/'DOS/FORMAT.COM')==m['source_sha256']
    # Include captured data/stack before CS. Do not import the entire stale64K
    # code dump as executable bytes. The relocated decoder is a provisional end.
    load=m['load_segment'];cs=m['application_entry']['cs'];end_segment=m['stop_cs']
    header=ram.read_bytes()[end_segment*16:end_segment*16+16]
    fields=struct.unpack('<8H',header)
    assert fields[7]==0x4252 and load+fields[6]==end_segment
    data=ram.read_bytes()[load*16:end_segment*16]
    image=out/'application-memory.bin';image.write_bytes(data)
    seeds={m['application_entry']['ip']};origins={}
    for path in (ROOT/'build/pcdos-diskutils-analysis/format').rglob('manifest.json'):
        d=json.loads(path.read_text());seed=d.get('analysis_seed',{})
        if seed.get('cs')==cs and d.get('code_sha256')==m['code_sha256']:
            seeds.add(seed['ip']);origins[str(path.relative_to(ROOT))]=sha(path)
    if args.extra_seeds:
        seeds.update(int(line.strip(),16) for line in args.extra_seeds.read_text().splitlines() if line.strip())
    seedfile=out/'seeds.txt';seedfile.write_text(''.join('%x\n'%ip for ip in sorted(seeds)))
    script=ROOT/'research/ghidra/DosWholeProgram.java'
    import_image=image;import_segment=load
    if args.split_segments:
        import_image=out/'code-memory.bin';import_image.write_bytes(ram.read_bytes()[cs*16:end_segment*16]);import_segment=cs
        data_image=out/'data-memory.bin';data_image.write_bytes(ram.read_bytes()[0x0f98*16:cs*16])
    command=['/opt/ghidra/support/analyzeHeadless',str(out/'project'),'FORMATWhole',
             '-import',str(import_image),'-loader','BinaryLoader','-loader-baseAddr','%04x:0000'%import_segment,
             '-processor',args.processor,'-noanalysis','-scriptPath',str(script.parent),
             '-postScript',script.name,str(out/'analysis'),'%04x'%cs,'0f98',
             '%x'%((end_segment-cs)*16),str(seedfile)]
    if args.split_segments:command.append(str(data_image))
    elif args.exit_sites:command.append('-')
    if args.exit_sites:command.append(str(args.exit_sites.resolve()))
    record=dict(exit_sites_sha256=sha(args.exit_sites) if args.exit_sites else None,processor=args.processor,split_segments=args.split_segments,import_image_sha256=sha(import_image),status='running',source='DOS/FORMAT.COM',source_sha256=m['source_sha256'],
        capture_manifest_sha256=sha(prior/'manifest.json'),ram_sha256=sha(ram),
        image_sha256=sha(image),physical_start=load*16,physical_end=end_segment*16,
        code_cs=cs,data_ds=0x0f98,entry_ip=m['application_entry']['ip'],
        inner_header_words=list(fields),header_paragraph_end_matches_decoder=True,
        initial_seed_count=len(seeds),extra_seeds_sha256=sha(args.extra_seeds) if args.extra_seeds else None,seed_origins=origins,script_sha256=sha(script),command=command,
        scope='Whole captured application-image analysis attempt; provisional end bound, indirect-flow and unclassified-range inventory required; not yet full decompilation',
        limitations=['Captured decoder replay stopped before application entry; initial data/stack context is not all runtime states',
                     'Program end inferred from relocated decoder start, not a final section-boundary proof',
                     'Outer/inner packing layers retained separately; no claim every overlay/indirect target is recovered'])
    report=out/'manifest.json';report.write_text(json.dumps(record,indent=2)+'\n')
    (out/'project').mkdir()
    with (out/'console.log').open('x') as log:
        rc=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,
            env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home')).returncode
    record['returncode']=rc;record['status']='analysis pass finished' if rc==0 and (out/'analysis/summary.txt').exists() else 'analysis failed'
    record['files']={str(p.relative_to(out)):sha(p) for p in (out/'analysis').rglob('*') if p.is_file()} if (out/'analysis').exists() else {}
    report.write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True)
    if record['status']=='analysis failed':raise SystemExit(1)


if __name__=='__main__':main()
