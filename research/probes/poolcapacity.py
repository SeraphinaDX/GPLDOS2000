# SPDX-License-Identifier: GPL-3.0-only
"""Exercise three dirty data sectors, capacity eviction, readback and close."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from consoleout import program as template
from boot import boot
from reference import Fat12
from voldata import Volume

def main():
 recency="--recency" in sys.argv
 candidate=pathlib.Path(sys.argv[1]).resolve();symbols={p[2]:int(p[0],16) for line in subprocess.check_output(['nm',str(candidate/'build/kernel.o')],text=True).splitlines() if len(p:=line.split())==3};s=template();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
 body='''mov dx,offset datafile
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset observe13
mov ax,0x2513
int 0x21
'''
 for i in range(3):body+=f'''mov bx,word ptr [handle]
xor cx,cx
mov dx,{i*512}
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset payload+{i}
mov cx,1
mov ah,0x40
int 0x21
jc failed
cmp ax,1
jne failed
'''
 if recency:
  body+='''mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset results+12
mov cx,1
mov ah,0x3f
int 0x21
jc failed
cmp byte ptr [results+12],0xc1
jne failed
mov bx,word ptr [handle]
xor cx,cx
mov dx,1536
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset payload+3
mov cx,1
mov ah,0x40
int 0x21
jc failed
'''
 body+='''push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
mov ax,0x1000
mov es,ax
'''+f'''mov cx,word ptr es:[{symbols['config_buffers_setting']}]
mov ax,word ptr es:[{symbols['buffer_pool_segment']}]
'''+'''mov es,ax
xor bx,bx
count_dirty:
test byte ptr es:[bx+1],2
jz count_next
inc word ptr [results+2]
count_next:
add bx,528
loop count_dirty
'''
 for i in range(4 if recency else 3):body+=f'''mov bx,word ptr [handle]
xor cx,cx
mov dx,{i*512}
mov ax,0x4200
int 0x21
jc failed
mov bx,word ptr [handle]
mov dx,offset results+{8+i}
mov cx,1
mov ah,0x3f
int 0x21
jc failed
cmp byte ptr [results+{8+i}],{0xc1+i}
jne failed
'''
 body+='mov bx,word ptr [handle]\nmov ah,0x3e\nint 0x21\njc failed\n';s=s[:a]+body+s[b:];s+='''
datafile: .asciz "FAULT.DAT"
handle: .word 0
payload: .byte 0xc1,0xc2,0xc3,0xc4
old13: .long 0
observe13:
pushf
cmp ah,3
jne observe_done
inc word ptr cs:[results]
mov word ptr cs:[results+4],cx
mov byte ptr cs:[results+6],dh
observe_done:
popf
ljmp cs:[old13]
''';rows=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-poolcapacity-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(s);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes();src=ROOT/'build/gpldos.img';original=src.read_bytes()
  for count in [1,2,3,15]:
   disk=Fat12(original)
   for name,data in [('CAP.COM',probe),('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes()),('FAULT.DAT',b'Q'*4096),('CONFIG.SYS',f'BUFFERS={count}\r\n'.encode()),('AUTOEXEC.BAT',b'@ECHO OFF\r\n')]:disk.replace(name,data)
   before=Volume(disk.data);chain=list(before.chain(before.lookup('FAULT.DAT')['cluster']));victim_lba=before.cluster_offset(chain[1])//before.bps;image=tmp/'a.img';image.write_bytes(disk.data);boot(image,b'A> ',[('cap',b'COUT PASS')],floppy_writable=True);v=Volume(image.read_bytes());raw=v.read_file('STATUS.BIN');expected=bytearray(b'Q'*4096)
   for i in range(4 if recency else 3):expected[i*512]=0xc1+i
   writes=int.from_bytes(raw[:2],'little');dirty=int.from_bytes(raw[2:4],'little');total=4 if recency else 3;assert writes==max(total-count,0) and dirty==min(count,total),(count,raw.hex());last_lba=raw[5]*36+raw[6]*18+(raw[4]&63)-1
   if recency and count==3:assert last_lba==victim_lba,(last_lba,victim_lba)
   assert raw[8:8+total]==bytes(range(0xc1,0xc1+total)) and v.read_file('FAULT.DAT')==expected and v.mirrors_equal() and src.read_bytes()==original
   row={'buffers':count,'writes_before_close':writes,'dirty_entries_before_close':dirty,'last_evicted_lba':last_lba if writes else None,'readback':raw[8:8+total].hex(),'file_sha256':hashlib.sha256(expected).hexdigest()};rows.append(row);print(json.dumps(row),flush=True)
 (ROOT/('build/poolrecency-results.json' if recency else 'build/poolcapacity-results.json')).write_text(json.dumps({'status':('read promotion/fourth-sector victim/readback/durable close pass at four capacities' if recency else 'three-sector data retention/oldest eviction/readback/durable close pass at four capacities'),'records':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(probe).hexdigest(),'scope':'Native data-only cache capacity; no metadata-pressure/reference-equivalence claim'},indent=2)+'\n')
if __name__=='__main__':main()
