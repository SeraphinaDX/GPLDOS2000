# SPDX-License-Identifier: GPL-3.0-only
"""Export both outer PKLITE execution phases; preserve source/capture identity."""
from pathlib import Path
import hashlib,json,os,struct,subprocess,argparse
ROOT=Path(__file__).resolve().parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve();out.mkdir(exist_ok=False)
 source=(ROOT/'DOS/FORMAT.COM').read_bytes();cap=ROOT/'build/pcdos-diskutils-analysis/format/capture';m=json.loads((cap/'manifest.json').read_text());ram=(cap/'ram.bin').read_bytes()
 assert sha(source)==m['source_sha256'] and sha(ram)==m['ram_sha256']
 words=struct.unpack_from('<14H',source);assert words[0]==0x5a4d and words[2]*512-(512-words[1])==len(source)
 load=0xf90;psp=load-16;body=bytearray(source[words[4]*16:]);relocs=[]
 for i in range(words[3]):
  off,seg=struct.unpack_from('<HH',source,words[12]+4*i);at=seg*16+off;old=struct.unpack_from('<H',body,at)[0];struct.pack_into('<H',body,at,(old+load)&65535);relocs.append(dict(offset=off,segment=seg,old=old,new=(old+load)&65535))
 copied=bytearray(ram[m['stop']['cs']*16:m['stop']['cs']*16+0x18a]);stop=m['stop']['ip'];copied[stop:stop+2]=bytes.fromhex(m['old_bytes'])
 assert copied==source[0xd4:0x25e]
 script=ROOT/'research/ghidra/DosWholeProgram.java';(out/'analysis-script.java').write_bytes(script.read_bytes())
 record=dict(status='running',source_sha256=sha(source),capture_manifest_sha256=sha((cap/'manifest.json').read_bytes()),ram_sha256=sha(ram),script_sha256=sha(script.read_bytes()),load_segment=load,mz_relocations=relocs,copied_decoder_source_range=[0xd4,0x25e],copied_decoder_byte_identical_after_restoring_stop=True,phases=[],limitations=['Captured PSP used for loader context; not every launch environment','Static exports do not prove packing algorithm semantics or runtime equivalence','Decoder segment changes and computed transfers require assembly review'])
 for name,cs,ds,image,seed,end,context,exit_sites in [
 ('setup',psp,psp,ram[psp*16:psp*16+256]+body[:0x54],0x100,0x154,dict(ES=psp,SS=(load+words[7])&65535,DF=0),[0x11a]),
 ('decode',m['stop']['cs'],psp,copied,0,0x18a,dict(ES=m['stop']['cs'],SS=0x1997,DF=0,DX=0x5e7),[])]:
  phase=out/name;phase.mkdir();(phase/'project').mkdir();binary=phase/'memory.bin';binary.write_bytes(image);(phase/'seeds.txt').write_text('%x\n'%seed);(phase/'exit-sites.txt').write_text(''.join('%x\n'%x for x in exit_sites));(phase/'context.properties').write_text(''.join('%s=%x\n'%(k,v) for k,v in context.items()))
  cmd=['/opt/ghidra/support/analyzeHeadless',str(phase/'project'),'FORMATOuter','-import',str(binary),'-loader','BinaryLoader','-loader-baseAddr','%04x:0000'%cs,'-processor','x86:LE:16:CapturedDOS2','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(phase/'analysis'),'%x'%cs,'%x'%ds,'%x'%end,str(phase/'seeds.txt'),'-',str(phase/'exit-sites.txt'),str(phase/'context.properties')]
  entry=dict(name=name,cs=cs,ds=ds,context=context,image_sha256=sha(image),command=cmd,status='running');record['phases'].append(entry);(out/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
  with (phase/'console.log').open('w') as log:rc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home')).returncode
  entry.update(returncode=rc,status='exported' if rc==0 and (phase/'analysis/summary.txt').exists() else 'failed');entry['analysis_files']={str(f.relative_to(phase)):sha(f.read_bytes()) for f in (phase/'analysis').rglob('*') if f.is_file()}
  (out/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
 record['status']='phase exports finished' if all(x['status']=='exported' for x in record['phases']) else 'failed';(out/'manifest.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'])
if __name__=='__main__':main()
