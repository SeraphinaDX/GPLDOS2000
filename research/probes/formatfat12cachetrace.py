# SPDX-License-Identifier: GPL-3.0-only
"""Observe native FORMAT cache-adjacent bytes at original INT25 read entry."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT/'tests')]
from reference import Fat12
from voldata import Volume
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--input',type=Path,default=ROOT/'build/format-fat12-cluster1365-fixture-v1/input.img');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 src=(ROOT/'build/format-fat12-cluster1365-native-v3/launcher.s').read_text();assert src.count('mov dx,offset utility\n')==1
 src=src.replace('mov dx,offset utility\n','''mov ax,0x3525
int 0x21
mov word ptr [old25],bx
mov word ptr [old25+2],es
mov dx,offset trace25
mov ax,0x2525
int 0x21
push cs
pop es
mov dx,offset utility
''',1).replace('mov word ptr [record+4],ax\n','''mov word ptr [record+4],ax
push ds
lds dx,dword ptr [old25]
mov ax,0x2525
int 0x21
pop ds
''',1)
 src+='''
trace25:
pushf
pusha
push ds
push es
mov bp,sp
cmp word ptr ss:[bp+22],0x7393
jne trace_chain
cmp cx,2
jne trace_chain
cmp al,2
jne trace_chain
mov al,'['
out 0xe9,al
mov al,'C'
out 0xe9,al
mov al,']'
out 0xe9,al
mov ax,ds
call emit_word
mov ax,bx
call emit_word
mov ax,cx
call emit_word
mov ax,dx
call emit_word
mov ax,word ptr ss:[bp+24]
call emit_word
mov es,ax
mov ax,word ptr es:[0x60ad]
call emit_word
mov ax,word ptr es:[0x6087]
call emit_word
mov ax,word ptr es:[0x6083]
call emit_word
mov ax,word ptr [bx+1024]
call emit_word
mov ax,word ptr [bx+1023]
call emit_word
trace_chain:
pop es
pop ds
popa
popf
jmp far ptr cs:[old25]
emit_word:
out 0xe9,al
xchg al,ah
out 0xe9,al
xchg al,ah
ret
old25:.long 0
'''
 (out/'launcher.s').write_text(src);subprocess.run(['as','--32',str(out/'launcher.s'),'-o',str(out/'launcher.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'launcher.com'),str(out/'launcher.o')],check=True)
 media=ROOT/'images/pcdos2000/disk01.img';original=media.read_bytes();utility=(ROOT/'DOS/FORMAT.COM').read_bytes();disk=Fat12(original)
 for name,data in [('FORMAT.COM',utility),('RUNFMT.COM',(out/'launcher.com').read_bytes()),('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRUNFMT.COM\r\n')]:disk.replace(name,data)
 image=out/'disposable.img';image.write_bytes(disk.data);before=a.input.read_bytes();hard=out/'logical-formatted.img';hard.write_bytes(before)
 report=dict(status='running',utility_sha256=hashlib.sha256(utility).hexdigest(),input_sha256=hashlib.sha256(before).hexdigest(),scope='Original FORMAT and DOS, parent INT25 entry logger; flags/registers restored before chain',limitations=['Logging changes parent size/timing; compare placement against unhooked run','Bytes observed before read; no breakpoint at actual word decode','Entry filter covers legacy two-sector reads returning to7393'])
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 try:
  log=boot(image,b'NATIVE FORMAT DONE',floppy_writable=True,hard_disk=hard,hard_disk_readonly=False,hard_disk_geometry=(100,16,63),startup_timeout=30);(out/'console.bin').write_bytes(log);volume=Volume(image.read_bytes());result=volume.read_file('FRES.BIN');(out/'result.bin').write_bytes(result);report['exit_words']=list(struct.unpack('<3H',result));records=[];pos=0
  while True:
   at=log.find(b'[C]',pos)
   if at<0:break
   values=struct.unpack_from('<10H',log,at+3);pos=at+23;records.append(dict(zip(['ds','bx','count','sector','caller_cs','candidate_cluster','cached_fat_sector','fat_byte_offset','beyond_word','last_word_before_read'],values)))
  report.update(status='observed',records=records,output_sha256=hashlib.sha256(hard.read_bytes()).hexdigest());assert report['exit_words'][-1]==0 and records
 finally:(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 assert media.read_bytes()==original and a.input.read_bytes()==before
 print(json.dumps(report),flush=True)
if __name__=='__main__':main()
