# SPDX-License-Identifier: GPL-3.0-only
"""Test pool-backed FAT12 word spanning sectors, then truncation invalidation."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from consoleout import program as template
from boot import boot
from reference import Fat12
from voldata import Volume

def main():
 base=pathlib.Path(sys.argv[1]).resolve();sym={p[2]:int(p[0],16) for line in subprocess.check_output(['nm',str(base/'build/kernel.o')],text=True).splitlines() if len(p:=line.split())==3};s=template();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
 read='''mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset buffer
mov cx,1024
mov ah,0x3f
int 0x21
jc failed
cmp ax,1024
jne failed
cmp byte ptr [buffer],'A'
jne failed
cmp byte ptr [buffer+512],'B'
jne failed
'''
 code='''mov dx,offset filename
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
'''+read+f'''mov ax,0x1000
mov es,ax
mov bx,word ptr es:[{sym['fs_fat_offset']}]
mov ax,word ptr es:[{sym['fs_fat_segment']}]
mov es,ax
mov word ptr es:[bx+1023],0
'''+read+f'''mov ax,0x1000
mov es,ax
mov bx,word ptr es:[{sym['fs_fat_offset']}]
mov ax,word ptr es:[{sym['fs_fat_segment']}]
mov es,ax
mov ax,word ptr es:[bx+1023]
mov word ptr [results],ax
and ax,0x0fff
cmp ax,685
jne failed
'''+'''mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
xor cx,cx
mov ah,0x40
int 0x21
jc failed
'''+f'''mov ax,0x1000
mov es,ax
mov cx,word ptr es:[{sym['config_buffers_setting']}]
mov ax,word ptr es:[{sym['buffer_pool_segment']}]
mov es,ax
xor bx,bx
scan:
test byte ptr es:[bx+1],1
jz scan_next
cmp byte ptr es:[bx],0
jne scan_next
cmp byte ptr es:[bx+2],2
jne scan_next
cmp word ptr es:[bx+4],2
jb scan_next
cmp word ptr es:[bx+4],3
ja scan_next
inc word ptr [results+2]
scan_next:
add bx,528
loop scan
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jc failed
'''
 s=s[:a]+code+s[b:];s+='\nfilename: .asciz "FATSPAN.DAT"\nhandle: .word 0\nbuffer: .space 1024\n'
 with tempfile.TemporaryDirectory(prefix='gpldos-fatreadcache-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(s);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes();src=ROOT/'build/gpldos.img';original=src.read_bytes();disk=Fat12(original)
  for name,data in [('FATCHECK.COM',probe),('KERNEL.SYS',(base/'build/kernel.bin').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\n')]:disk.replace(name,data)
  v=Volume(disk.data);v.add_file('FATSPAN.DAT',b'A'*512+b'B'*512,first_cluster=682);assert v.get(682)==685;neighbor=v.get(683);image=tmp/'a.img';image.write_bytes(v.data);boot(image,b'A> ',[('fatcheck',b'COUT PASS')],floppy_writable=True);v=Volume(image.read_bytes());raw=v.read_file('STATUS.BIN');assert int.from_bytes(raw[:2],'little')&4095==685 and raw[2:4]==b'\0\0';assert v.get(683)==neighbor
  assert v.read_file('FATSPAN.DAT')==b'' and v.get(682)==v.get(685)==0 and v.mirrors_equal() and src.read_bytes()==original
  report={'status':'FAT12 cross-sector cached word restores poisoned image; truncation invalidates both cached sectors and frees chain','cluster':682,'adjacent_cluster_683_preserved':neighbor,'fat_byte_offset':1023,'restored_word':int.from_bytes(raw[:2],'little'),'cached_fat_entries_after_truncate':int.from_bytes(raw[2:4],'little'),'kernel_sha256':hashlib.sha256((base/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(probe).hexdigest(),'scope':'native clean FAT read cache and invalidation; pending dirty FAT writer is still legacy'};(ROOT/'build/fatreadcache-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
