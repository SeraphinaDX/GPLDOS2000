# SPDX-License-Identifier: GPL-3.0-only
"""Capture PC DOS buffer list after A/B/A/C reads without writing trace files."""
import pathlib,sys,importlib.util,struct,json,hashlib,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
base=pathlib.Path(__file__).with_name('capturekernel.py');spec=importlib.util.spec_from_file_location('capturekernel',base);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
OriginalFat12=m.Fat12
class FixtureFat12(OriginalFat12):
 def __init__(self,data):
  super().__init__(data);super().replace('READS.DAT',b'A'*512+b'B'*512+b'C'*512)
 def replace(self,name,data):
  if name=='CONFIG.SYS':data=b'BUFFERS=4\r\n'
  return super().replace(name,data)
m.Fat12=FixtureFat12
prefix='''mov dx,offset tracefile
mov ax,0x3d00
int 0x21
jc trace_fail
mov word ptr [tracehandle],ax
'''
for i,off in enumerate([0,512,0,1024]):
 prefix+=f'''mov bx,word ptr [tracehandle]
xor cx,cx
mov dx,{off}
mov ax,0x4200
int 0x21
jc trace_fail
mov bx,word ptr [tracehandle]
mov dx,offset tracebyte
mov cx,1
mov ah,0x3f
int 0x21
jc trace_fail
cmp ax,1
jne trace_fail
mov di,offset trace_records+{i*84}
call trace_snapshot
'''
extra='''
trace_snapshot:
pusha
push ds
push es
push di
mov ah,0x52
int 0x21
les bx,dword ptr es:[bx+0x12]
les si,dword ptr es:[bx]
mov ax,es
mov ds,ax
push cs
pop es
pop di
mov ax,si
stosw
mov ax,ds
stosw
mov cx,4
trace_node:
push cx
push si
mov cx,10
rep movsw
pop si
mov si,word ptr [si]
pop cx
loop trace_node
pop es
pop ds
popa
ret
trace_fail:
mov al,'!'
out 0xe9,al
cli
hlt
jmp trace_fail
tracefile: .asciz "READS.DAT"
tracehandle: .word 0
tracebyte: .byte 0
trace_records: .space 336
'''
m.ASM=m.ASM.replace('_start:\n','_start:\n'+prefix,1)+extra
if '--reuse' not in sys.argv:m.main()
out=pathlib.Path(sys.argv[1]).resolve();ram=(out/'ram.bin').read_bytes();manifest=json.loads((out/'manifest.json').read_text());manifest['config']='BUFFERS=4\r\n';manifest['capture_kind']='buffer recency A/B/A/C';(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
symbols={p[2]:int(p[0],16) for line in subprocess.check_output(['nm',str(out/'capture.o')],text=True).splitlines() if len(p:=line.split())==3};pos=manifest['probe_cs']*16+0x100+symbols['trace_records'];raw=ram[pos:pos+336];vol=m.Volume((out/'disposable.img').read_bytes());e=vol.lookup('READS.DAT');clusters=list(vol.chain(e['cluster']));lbas=[vol.cluster_offset(c)//512 for c in clusters];assert len(lbas)==3;names=dict(zip(lbas,['A','B','C']));phases=[]
for i in range(4):
 b=raw[i*84:(i+1)*84];nodes=[]
 for k in range(4):
  h=b[4+k*20:24+k*20];lba=int.from_bytes(h[6:10],'little');nodes.append({'next':int.from_bytes(h[:2],'little'),'previous':int.from_bytes(h[2:4],'little'),'volume':h[4],'flags':h[5],'lba':lba,'fixture_sector':names.get(lba) if h[4]==0 else None,'raw':h.hex()})
 order=[n['fixture_sector'] for n in nodes if n['fixture_sector']];phases.append({'read':['A','B','A','C'][i],'head':int.from_bytes(b[:2],'little'),'segment':int.from_bytes(b[2:4],'little'),'fixture_order_from_head':order,'nodes':nodes})
print(json.dumps(phases,indent=2));assert phases[1]['fixture_order_from_head']==['A','B'];assert phases[2]['fixture_order_from_head']==['B','A'];assert phases[3]['fixture_order_from_head']==['B','A','C']
(out/'recency-findings.json').write_text(json.dumps({'status':'A/B/A/C promotes repeated A behind B; final retained order B/A/C from list head','phases':phases,'fixture_lbas':lbas,'runtime_ram_sha256':hashlib.sha256(ram).hexdigest(),'probe_sha256':hashlib.sha256((out/'capture.com').read_bytes()).hexdigest(),'scope':'Read-access promotion with BUFFERS4 and one regular file; not every replacement/caller path'},indent=2)+'\n')
