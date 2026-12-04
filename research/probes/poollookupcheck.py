# SPDX-License-Identifier: GPL-3.0-only
"""Poison staging bytes to prove pool contents drive cached reads and flushes."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from consoleout import program as template
from boot import boot
from reference import Fat12
from voldata import Volume

def main():
 tag=sys.argv[sys.argv.index("--report-tag")+1] if "--report-tag" in sys.argv else ""
 drive_b="--drive-b" in sys.argv
 candidate=pathlib.Path(sys.argv[1]).resolve();syms={p[2]:int(p[0],16) for line in subprocess.check_output(['nm',str(candidate/'build/kernel.o')],text=True).splitlines() if len(p:=line.split())==3};s=template();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
 code='''mov dx,offset pool_file
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [pool_handle],ax
mov bx,ax
mov dx,offset pool_byte
mov cx,1
mov ah,0x40
int 0x21
jc failed
mov ax,0x1000
mov es,ax
'''+f'''mov ax,word ptr es:[{syms['buffer_pool_segment']}]
mov word ptr [results],ax
mov byte ptr es:[{syms['data_buffer_bytes']}],0xa1
'''+'''mov es,ax
mov ax,word ptr es:[0]
mov word ptr [results+2],ax
mov ax,word ptr es:[4]
mov word ptr [results+4],ax
mov bx,word ptr [pool_handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [pool_handle]
mov dx,offset results+16
mov cx,1
mov ah,0x3f
int 0x21
jc failed
cmp ax,1
jne failed
cmp byte ptr [results+16],0xc7
jne failed
mov ax,0x1000
mov es,ax
'''+f'''mov byte ptr es:[{syms['data_buffer_bytes']}],0xb2
'''+'''mov bx,word ptr [pool_handle]
mov ah,0x3e
int 0x21
jc failed
mov ax,word ptr [results]
mov es,ax
mov al,byte ptr es:[1]
mov byte ptr [results+6],al
'''
 s=s[:a]+code+s[b:];s+='\npool_file: .asciz "FAULT.DAT"\npool_handle: .word 0\npool_byte: .byte 0xc7\n';records=[]
 if drive_b:s=s.replace('pool_file: .asciz \"FAULT.DAT\"','pool_file: .byte '+','.join(str(x) for x in b'B:\\FAULT.DAT\x00'),1)
 with tempfile.TemporaryDirectory(prefix='gpldos-poollookup-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(s);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes();src=ROOT/'build/gpldos.img';original=src.read_bytes()
  for count in ([1] if "--only-count1" in sys.argv else [1,2,15]):
   disk=Fat12(original)
   for name,data in [('POOL.COM',probe),('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes()),('CONFIG.SYS',f'BUFFERS={count}\r\n'.encode()),('AUTOEXEC.BAT',b'@ECHO OFF\r\n'),('FAULT.DAT',b'Q'*4096)]:disk.replace(name,data)
   other=tmp/'b.img';other.write_bytes(disk.data);v=Volume(disk.data);entry=v.lookup('FAULT.DAT');lba=v.cluster_offset(entry['cluster'])//v.bps;image=tmp/'a.img';image.write_bytes(disk.data);boot(image,b'A> ',[('pool',b'COUT PASS')],floppy_writable=True,**({'extra_image':other,'extra_floppy_writable':True} if drive_b else {}));v=Volume(image.read_bytes());raw=v.read_file('STATUS.BIN');data=Volume(other.read_bytes()).read_file('FAULT.DAT') if drive_b else v.read_file('FAULT.DAT');assert raw[2:4]==bytes([int(drive_b),3]) and int.from_bytes(raw[4:6],'little')==lba;assert raw[6]==0 and raw[16]==0xc7;assert data==b'\xc7'+b'Q'*4095;assert v.mirrors_equal() and src.read_bytes()==original
   row={'buffers':count,'raw':raw.hex(),'file_sha256':hashlib.sha256(data).hexdigest(),'pool_volume':raw[2],'pool_flags_before':raw[3],'pool_flags_after':raw[6]};records.append(row);print(json.dumps(row),flush=True)
 (ROOT/('build/poollookup-check'+('-b' if drive_b else '')+('-'+tag if tag else '')+'.json')).write_text(json.dumps({'status':'pool survives staging corruption for cached read and physical flush; entry invalidated on successful flush','records':records,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(probe).hexdigest(),'scope':'Pool backing and volume/LBA tag only; single-sector replacement remains'},indent=2)+'\n')
if __name__=='__main__':main()
