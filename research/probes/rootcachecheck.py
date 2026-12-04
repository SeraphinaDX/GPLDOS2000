# SPDX-License-Identifier: GPL-3.0-only
"""Count physical root reads for a warm lookup and after disk reset."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from consoleout import program as template
from boot import boot
from reference import Fat12
from voldata import Volume

def main():
 base=pathlib.Path(sys.argv[1]).resolve();s=template();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
 op='''mov dx,offset filename
mov ax,0x3d00
int 0x21
jc failed
mov bx,ax
mov ah,0x3e
int 0x21
jc failed
'''
 code=op+'''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset observe13
mov ax,0x2513
int 0x21
'''+op+'''mov ax,word ptr [root_reads]
mov word ptr [results],ax
mov ah,0x0d
int 0x21
'''+op+'''mov ax,word ptr [root_reads]
mov word ptr [results+2],ax
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
'''
 s=s[:a]+code+s[b:];s+='''
filename: .asciz "FAULT.DAT"
old13: .long 0
root_reads: .word 0
observe13:
pushf
push bx
cmp ah,2
jne observe_done
cmp dl,0
jne observe_done
cmp ch,0
jne observe_done
cmp dh,1
jne observe_done
mov bl,cl
and bl,63
cmp bl,2
jb observe_done
cmp bl,15
ja observe_done
inc word ptr cs:[root_reads]
observe_done:
pop bx
popf
ljmp cs:[old13]
'''
 with tempfile.TemporaryDirectory(prefix='gpldos-rootcache-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(s);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes();src=ROOT/'build/gpldos.img';original=src.read_bytes();disk=Fat12(original)
  for name,data in [('RCACHE.COM',probe),('KERNEL.SYS',(base/'build/kernel.bin').read_bytes()),('FAULT.DAT',b'Q'*4096),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\n')]:disk.replace(name,data)
  v=Volume(disk.data);assert v.root_start==19 and v.root_sectors==14;image=tmp/'a.img';image.write_bytes(disk.data);boot(image,b'A> ',[('rcache',b'COUT PASS')],floppy_writable=True);v=Volume(image.read_bytes());data=v.read_file('STATUS.BIN');warm=int.from_bytes(data[:2],'little');after=int.from_bytes(data[2:4],'little');assert warm==0 and after>0,(warm,after);assert v.mirrors_equal() and v.read_file('FAULT.DAT')==b'Q'*4096 and src.read_bytes()==original
  report={'status':'warm root lookup avoids physical reads; reset purges cache and next lookup reads media','warm_root_requests':warm,'root_requests_after_reset':after,'kernel_sha256':hashlib.sha256((base/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(probe).hexdigest(),'scope':'native clean root cache, BUFFERS15; no FAT/subdirectory/shared-dirty-pressure equivalence claim'};(ROOT/'build/rootcache-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
