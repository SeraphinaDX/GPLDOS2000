# SPDX-License-Identifier: GPL-3.0-only
"""Independent FORMAT PKLITE bitstream/relocation decoder; research artifacts only."""
from pathlib import Path
import argparse,hashlib,json,struct
ROOT=Path(__file__).resolve().parents[2]
def digest(b):return hashlib.sha256(b).hexdigest()
def recover(source,ram,m):
 # CS0004 adds 002E paragraphs to PSP: stream starts at file0260,
 # two bytes after the end of the copied decoder. CS000C..0027 move it.
 start=0x260;stream=source[start:];pos=0
 def byte():
  nonlocal pos
  assert pos<len(stream),('read past original file',pos)
  value=stream[pos];pos+=1;return value
 def word():return byte()|(byte()<<8)
 bits=word();remaining=16
 def bit():
  nonlocal bits,remaining
  value=bits&1;bits>>=1;remaining-=1
  # Reload immediately, preserving carry, as CS003A..0062 do.
  if remaining==0:bits=word();remaining=16
  return value
 table=source[0x236:0x25e];output=bytearray();literals=0;copies=0;ledger=[]
 while True:
  before=pos;begin=len(output)
  if bit()==0:
   output.append(byte());literals+=1;continue
  index=(bit()<<1)|bit()
  if index:
   index=(index<<1)|bit()
   if index>=6:index=(index<<1)|bit()
  count=table[index]
  if count==10:
   extra=byte();count+=extra
   if extra==255:break
  distance=0
  if count!=2 and bit()==0:
   prefix=(bit()<<2)|(bit()<<1)|bit()
   if prefix>=2:
    prefix=(prefix<<1)|bit()
    if prefix>=8:
     prefix=(prefix<<1)|bit()
     if prefix>=23:
      prefix=((prefix<<1)|bit())&0xdf
      distance=prefix<<8
     else:distance=table[0x10+prefix]<<8
    else:distance=table[0x10+prefix]<<8
   else:distance=table[0x10+prefix]<<8
  distance|=byte()
  assert 0<distance<=len(output),('invalid back reference',pos,len(output),count,distance)
  for _ in range(count):output.append(output[-distance])
  copies+=1;ledger.append(dict(input_before=before,input_after=pos,output_begin=begin,output_end=len(output),distance=distance))
 terminator=pos;unrelocated=bytes(output);relocs=[];load=0xf90
 while True:
  count=byte()
  if count==0:break
  segment=word()
  for _ in range(count):
   offset=word();at=segment*16+offset;assert at+2<=len(output)
   old=struct.unpack_from('<H',output,at)[0];struct.pack_into('<H',output,at,(old+load)&65535);relocs.append(dict(segment=segment,offset=offset,image_offset=at,old=old,new=(old+load)&65535))
 ss,sp,cs,ip=[word() for _ in range(4)]
 entry=dict(cs=(load+cs)&65535,ip=ip,ss=(load+ss)&65535,sp=sp,ds=load-16)
 assert entry=={k:m['application_entry'][k] for k in ['cs','ip','ds']}|dict(ss=m['application_entry']['ss'],sp=m['application_entry']['sp_after_retf'])
 captured=ram[load*16:load*16+len(output)]
 assert output==captured,('capture differences',sum(a!=b for a,b in zip(output,captured)),len(output))
 return output,unrelocated,dict(status='passed',source_sha256=digest(source),ram_sha256=digest(ram),stream_file_start=start,stream_bytes_consumed=pos,stream_file_end_exclusive=start+pos,source_trailing_bytes=len(source)-start-pos,terminator_stream_offset=terminator,literal_count=literals,copy_count=copies,decoded_bytes=len(output),decoded_relocated_sha256=digest(output),decoded_unrelocated_sha256=digest(unrelocated),relocations=relocs,entry=entry,captured_image_byte_identical=True,copy_ledger=ledger,limitations=['High-level reconstruction checked for this supplied executable and capture; not a general PKLITE implementation','Runtime allocation failure behavior and all launch contexts not validated'])
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False)
 cap=ROOT/'build/pcdos-diskutils-analysis/format/capture';m=json.loads((cap/'manifest.json').read_text());source=(ROOT/'DOS/FORMAT.COM').read_bytes();ram=(cap/'ram.bin').read_bytes();assert digest(source)==m['source_sha256'] and digest(ram)==m['ram_sha256']
 try:output,raw,report=recover(source,ram,m)
 except Exception as e:
  (a.output/'validation.json').write_text(json.dumps(dict(status='failed',error=repr(e),source_sha256=digest(source)),indent=2)+'\n');raise
 (a.output/'decoded-relocated.bin').write_bytes(output);(a.output/'decoded-unrelocated.bin').write_bytes(raw);(a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS',report['decoded_bytes'],'bytes;',len(report['relocations']),'relocations;',report['source_trailing_bytes'],'trailing file bytes')
if __name__=='__main__':main()
