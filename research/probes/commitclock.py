# SPDX-License-Identifier: GPL-3.0-only
"""Commit timestamp lifecycle with and without duplicated file handles."""
import pathlib,sys,tempfile,subprocess,json,struct,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from fileclock import program as original_program
from boot import boot
from reference import Fat12
from voldata import Volume

def program(duplicate,explicit=False):
 s=original_program()
 if explicit:
  old='mov cx,4\nmov ah,0x40\nint 0x21\nmov ax,0x5700'
  new='mov cx,4\nmov ah,0x40\nint 0x21\nmov cx,0x0842\nmov dx,0x2a23\nmov ax,0x5701\nint 0x21\nmov ax,0x5700'
  assert s.count(old)==1;s=s.replace(old,new,1)
 if duplicate:s=s.replace('mov word ptr [handle],ax\nmov bx,ax','mov word ptr [handle],ax\nmov bx,ax\nmov ah,0x45\nint 0x21\nmov word ptr [alias],ax\nmov bx,word ptr [handle]',1)
 needle='mov bx,word ptr [handle]\nmov ah,0x3e\nint 0x21'
 close_alias='mov bx,word ptr [alias]\nmov ah,0x3e\nint 0x21\n' if duplicate else ''
 code='''mov bx,word ptr [handle]
mov ah,0x68
int 0x21
jc failed
mov bx,word ptr [handle]
mov ax,0x5700
int 0x21
mov word ptr [results+16],cx
mov word ptr [results+18],dx
mov cx,0x0f00
xor dx,dx
mov ah,0x2d
int 0x21
'''+close_alias+'''mov bx,word ptr [handle]
mov ax,0x5700
int 0x21
mov word ptr [results+20],cx
mov word ptr [results+22],dx
mov cx,0x1000
xor dx,dx
mov ah,0x2d
int 0x21
'''+needle
 assert s.count(needle)==1;s=s.replace(needle,code,1).replace('mov cx,16\nmov ah,0x40','mov cx,24\nmov ah,0x40',1).replace('results: .space 16','results: .space 24\nalias: .word 0',1)
 s+='\nfailed:\nmov al,33\nout 0xe9,al\nmov ax,0x4c01\nint 0x21\n';return s

def main():
 kernel=pathlib.Path(sys.argv[1]).resolve();records=[];explicit='--explicit' in sys.argv
 with tempfile.TemporaryDirectory(prefix='gpldos-commit-clock-') as t:
  tmp=pathlib.Path(t)
  for dup in [False,True]:
   (tmp/'p.s').write_text(program(dup,explicit));subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes()
   for native in [False,True]:
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes();disk=Fat12(original);disk.replace('FCLK.COM',probe);disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nFCLK\r\n')
    if native:disk.replace('KERNEL.SYS',kernel.read_bytes())
    image=tmp/'disk.img';image.write_bytes(disk.data);boot(image,b'A> ' if native else b'FILECLOCK PASS',[('fclk',b'FILECLOCK PASS')] if native else (),floppy_writable=True)
    v=Volume(image.read_bytes());data=v.read_file('RESULT.BIN');assert len(data)==24 and v.read_file('NEW.DAT')==b'data' and v.mirrors_equal() and source.read_bytes()==original
    row={'explicit_time':explicit,'native':native,'duplicate':dup,'times':[list(struct.unpack_from('<2H',data,i)) for i in range(0,24,4)],'probe_sha256':hashlib.sha256(probe).hexdigest(),'kernel_sha256':hashlib.sha256(kernel.read_bytes()).hexdigest() if native else None};records.append(row);print(json.dumps(row),flush=True)
 (ROOT/'build'/('commitclock-explicit-results.json' if explicit else 'commitclock-results.json')).write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
