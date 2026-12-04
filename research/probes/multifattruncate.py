# SPDX-License-Identifier: GPL-3.0-only
"""Two dirty floppy FATs: reset fault order, phase and final allocation evidence."""
import argparse,pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'tools')]
from consoleout import program as template
from boot import boot
from reference import Fat12
from voldata import Volume
from mkvol import blank

def program(action,carry,reverse,redirty=False,observe=False):
 s=template();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
 body=''
 for i in ([1,0] if reverse else [0,1]):
  body+=f'''mov dx,offset name{i}
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handles+{i*2}],ax
mov bx,ax
xor cx,cx
mov ah,0x40
int 0x21
jc failed
'''
 if redirty:
  i=1 if reverse else 0
  body+=f'''mov bx,word ptr [handles+{i*2}]
mov ah,0x68
int 0x21
jc failed
mov bx,word ptr [handles+{i*2}]
mov dx,offset dirty_byte
mov cx,1
mov ah,0x40
int 0x21
jc failed
mov bx,word ptr [handles+{i*2}]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handles+{i*2}]
xor cx,cx
mov ah,0x40
int 0x21
jc failed
'''
 body+='''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
mov dx,offset fault24
mov ax,0x2524
int 0x21
mov ah,0x0d
'''+('stc' if carry else 'clc')+'''
int 0x21
mov word ptr [results],ax
pushf
pop ax
and ax,1
mov word ptr [results+2],ax
xor bx,bx
mov ah,0x59
int 0x21
mov word ptr [results+8],ax
mov word ptr [results+10],bx
mov word ptr [results+12],cx
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
'''
 for i in [0,1]:
  body+=f'''mov bx,word ptr [handles+{i*2}]
mov ah,0x3e
int 0x21
mov word ptr [results+{16+i*4}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{18+i*4}],ax
'''
 s=s[:a]+body+s[b:];s=s.replace('mov cx,24\nmov ah,0x40','mov cx,96\nmov ah,0x40',1).replace('results: .space 24','results: .space 96',1)
 s+='''
dirty_byte: .byte 90
handles: .space 4
name0: .asciz "A:\\FAULT.DAT"
name1: .asciz "B:\\FAULT.DAT"
old13: .long 0
old24: .long 0
fault_enabled: .byte 1
fault13:
cmp ah,3
jne chain13
cmp byte ptr cs:[fault_enabled],0
je chain13
push bp
mov bp,sp
or word ptr ss:[bp+6],1
pop bp
mov ah,3
iret
chain13:
ljmp cs:[old13]
fault24:
push bx
mov bx,word ptr cs:[results+4]
cmp bx,8
jae log_done
shl bx,2
mov word ptr cs:[results+32+bx],ax
mov word ptr cs:[results+34+bx],di
log_done:
inc word ptr cs:[results+4]
pop bx
'''
 s+=('mov byte ptr cs:[fault_enabled],0\nmov al,1\n' if action==1 else 'mov al,3\n')+'iret\n'
 if observe:
  i=1 if reverse else 0
  assert redirty
  write=f"mov bx,word ptr [handles+{i*2}]\nmov dx,offset dirty_byte\nmov cx,1\nmov ah,0x40\nint 0x21\njc failed\n"
  hook='''mov ax,0x3513
int 0x21
mov word ptr [observe_old13],bx
mov word ptr [observe_old13+2],es
mov dx,offset observe13
mov ax,0x2513
int 0x21
'''
  capture='''mov word ptr [results+74],ax
pushf
pop ax
and ax,1
mov word ptr [results+76],ax
push ds
lds dx,dword ptr [observe_old13]
mov ax,0x2513
int 0x21
pop ds
cmp word ptr [results+76],0
jne failed
'''
  assert s.count(write)==1
  s=s.replace(write,hook+write.removesuffix('jc failed\n')+capture,1)
  s+='''\nobserve_old13: .long 0
observe13:
cmp ah,3
jne observe_chain
inc word ptr cs:[results+72]
observe_chain:
ljmp cs:[observe_old13]
'''
 return s

def main():
 p=argparse.ArgumentParser();p.add_argument('kernel',type=pathlib.Path);p.add_argument('--action',type=int,choices=[1,3],default=3);p.add_argument('--set-carry',action='store_true');p.add_argument('--reverse',action='store_true');p.add_argument('--observe-extension',action='store_true');p.add_argument('--redirty-first',action='store_true');p.add_argument('--tag',required=True);args=p.parse_args();source=program(args.action,args.set_carry,args.reverse,args.redirty_first,args.observe_extension);records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-multifat-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(source);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes()
  for native in [False,True]:
   src=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=src.read_bytes();disk=Fat12(original)
   for name,data in [('MFT.COM',probe),('FAULT.DAT',b'Q'*4096),('AUTOEXEC.BAT',b'@ECHO OFF\r\nMFT\r\n'),('CONFIG.SYS',b'')]:disk.replace(name,data)
   if native:disk.replace('KERNEL.SYS',args.kernel.read_bytes())
   image=tmp/'a.img';image.write_bytes(disk.data);v=Volume(blank((ROOT/'build/boot.bin').read_bytes(),None));v.add_file('FAULT.DAT',b'R'*4096,first_cluster=2);other=tmp/'b.img';other.write_bytes(v.data)
   before_volumes=[Volume(image.read_bytes()),Volume(other.read_bytes())];chains=[list(vol.chain(vol.lookup('FAULT.DAT')['cluster'])) for vol in before_volumes]
   boot(image,b'A> ' if native else b'COUT PASS',[('mft',b'COUT PASS')] if native else (),extra_image=other,floppy_writable=True,extra_floppy_writable=True)
   a=Volume(image.read_bytes());b=Volume(other.read_bytes());data=a.read_file('STATUS.BIN');assert len(data)==96 and a.mirrors_equal() and b.mirrors_equal() and src.read_bytes()==original
   before_counts=[sum(vol.get(c)!=0 for c in range(2,vol.clusters+2)) for vol in before_volumes];status_clusters=len(list(a.chain(a.lookup('STATUS.BIN')['cluster'])))
   word=lambda off:int.from_bytes(data[off:off+2],'little')
   row={'extension_write_requests':word(72),'extension_ax':word(74),'extension_cf':word(76),'native':native,'reset_ax':word(0),'reset_cf':word(2),'callbacks':word(4),'log':[[word(32+4*i),word(34+4*i)] for i in range(min(word(4),8))],'extended':data[8:14].hex(),'close_carry':[word(18),word(22)],'volumes':[{'size':vol.lookup('FAULT.DAT')['size'],'cluster':vol.lookup('FAULT.DAT')['cluster'],'allocated':sum(vol.get(c)!=0 for c in range(2,vol.clusters+2)),'allocation_delta_excluding_status':sum(vol.get(c)!=0 for c in range(2,vol.clusters+2))-before_counts[index]-(status_clusters if index==0 else 0),'original_file_clusters_still_allocated':sum(vol.get(c)!=0 for c in chains[index])} for index,vol in enumerate([a,b])]};records.append(row);print(json.dumps(row),flush=True)
 (ROOT/'build'/('multifattruncate-'+args.tag+'.json')).write_text(json.dumps({'scenario':{**vars(args),'kernel':str(args.kernel)},'kernel_sha256':hashlib.sha256(args.kernel.read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(probe).hexdigest(),'records':records},indent=2)+'\n')
if __name__=='__main__':main()
