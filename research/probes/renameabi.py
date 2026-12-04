# SPDX-License-Identifier: GPL-3.0-only
"""Capture raw registers for six native successful AH56 renames."""
import argparse,hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
for name in ['tests','research/probes']:sys.path.insert(0,str(ROOT/name))
from boot import boot
from reference import Fat12
from voldata import Volume

def main():
 p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);p.add_argument('--paths',action='store_true');a=p.parse_args();rows=[]
 targets=[f'Z56B{i}.DAT' for i in range(6)]
 if a.paths:
  for i in [2,3]:targets[i]='SDIR\\'+targets[i]
 with tempfile.TemporaryDirectory(prefix='rename-abi-') as tmp:
  work=Path(tmp);code='.intel_syntax noprefix\n.code16\n.global _start\n_start:\nmov word ptr [own_cs],cs\n'
  for i in range(6):
   code+=f'''push cs
pop ds
push cs
pop es
mov bx,0x369a
mov cx,0x2468
mov si,0x1357
mov bp,0x47ab
mov dx,offset old{i}
mov di,offset new{i}
mov ax,{0x5600+[0,127,255][i%3]}
stc
int 0x21
'''
   for j,reg in enumerate(['ax','bx','cx','dx','si','di','bp']):code+=f'mov word ptr cs:[record+{i*20+j*2}],{reg}\n'
   code+=f'pushf\npop word ptr cs:[record+{i*20+14}]\nmov word ptr cs:[record+{i*20+16}],ds\nmov word ptr cs:[record+{i*20+18}],es\n'
  code+='''push cs
pop ds
mov si,offset marker
mov cx,126
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,7
emit_done:
lodsb
out 0xe9,al
loop emit_done
stop:
jmp stop
marker: .ascii "R56!"
own_cs: .word 0
record: .space 120
done: .ascii "R56DONE"
'''
  for i in range(6):
   target=targets[i].replace('\\','\\\\')
   code+=f'old{i}: .asciz "A:Z56A{i}.DAT"\nnew{i}: .asciz "A:{target}"\n'
  (work/'p.s').write_text(code)
  subprocess.run(['as','--32','-o',str(work/'p.o'),str(work/'p.s')],check=True)
  subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'p.com'),str(work/'p.o')],check=True)
  for native in [False,True]:
   source=a.package/'gpldos-boot.img' if native else ROOT/'images/pcdos2000/disk01.img'
   original=source.read_bytes();disk=Fat12(original)
   disk.replace('R56.COM',(work/'p.com').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n')
   disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nR56.COM\r\n')
   for i in range(6):disk.replace(f'Z56A{i}.DAT',f'payload {i}\r\n'.encode())
   if a.paths:
    for name in ['SDIR','Z56A4.DAT','Z56A5.DAT']:disk.replace(name,bytes(512))
   v=Volume(disk.data)
   for i in range(3,6):v.data[v.lookup(f'Z56A{i}.DAT')['offset']+11]=1
   if a.paths:
    for name in ['SDIR','Z56A4.DAT','Z56A5.DAT']:
     entry=v.lookup(name);offset=entry['offset'];cluster=entry['cluster']
     v.data[offset+11]=0x10;struct.pack_into('<I',v.data,offset+28,0)
     pos=v.cluster_offset(cluster);v.data[pos:pos+512]=bytes(512)
     v.data[pos:pos+11]=b'.          ';v.data[pos+11]=0x10
     struct.pack_into('<H',v.data,pos+26,cluster)
     v.data[pos+32:pos+43]=b'..         ';v.data[pos+43]=0x10
   disk.data=v.data;before={i:(v.lookup(f'Z56A{i}.DAT'),v.read_file(f'Z56A{i}.DAT')) for i in range(6)}
   image=work/'a.img';image.write_bytes(disk.data)
   log=boot(image,b'R56DONE',floppy_writable=True);start=log.index(b'R56!')+4
   cs=struct.unpack_from('<H',log,start)[0];after=Volume(image.read_bytes());captures=[]
   for i in range(6):
    words=list(struct.unpack_from('<10H',log,start+2+i*20));captures.append(words)
    assert not words[7]&1,(native,i,words)
    entry,data=before[i];current=after.lookup(targets[i])
    if a.paths and i in [2,3]:
     assert {k:v for k,v in current.items() if k!='offset'}=={k:v for k,v in entry.items() if k!='offset'}
    else:assert current==entry
    assert after.read_file(targets[i])==data
    try:after.lookup(f'Z56A{i}.DAT')
    except FileNotFoundError:pass
    else:raise AssertionError('source remains')
   assert after.mirrors_equal() and source.read_bytes()==original
   rows.append(dict(runtime='GPL-DOS' if native else 'PC DOS',cs=cs,registers=captures,paths=a.paths,
      probe_sha256=hashlib.sha256((work/'p.com').read_bytes()).hexdigest(),source_sha256=hashlib.sha256(original).hexdigest()))
   print(rows[-1],flush=True)
   a.output.write_text(json.dumps(dict(status='observed',rows=rows,register_order=['AX','BX','CX','DX','SI','DI','BP','FLAGS','DS','ES'],
      inputs='AL0/7F/FF on normal then readonly files, BX369A CX2468 SI1357 BP47AB, CF set',
      limitations=['Six A: fixtures per variant; not complete AH56 ABI recovery']),indent=2)+'\n')
if __name__=='__main__':main()
