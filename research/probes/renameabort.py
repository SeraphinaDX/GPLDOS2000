# SPDX-License-Identifier: GPL-3.0-only
"""Protected rename Abort: parent status, vectors, SFTs and later EXEC."""
import argparse,hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
for name in ['tests','tools','research/probes']:sys.path.insert(0,str(ROOT/name))
from boot import boot
from reference import Fat12
from voldata import Volume
from mkvol import blank
from driverabort import program as old_parent

PARENT='''.intel_syntax noprefix
.code16
.global _start
_start:
cli
mov sp,0x3000
sti
mov bx,0x300
mov ah,0x4a
int 0x21
jc failed
call count_sfts
mov word ptr [record+12],ax
mov ax,0x3524
int 0x21
mov word ptr [before24],bx
mov word ptr [before24+2],es
push cs
pop es
mov word ptr [params+4],cs
mov dx,offset child
mov bx,offset params
mov ax,0x4b00
int 0x21
jc failed
mov ah,0x4d
int 0x21
mov word ptr [record],ax
pushf
pop dx
and dx,1
mov word ptr [record+2],dx
mov ah,0x4d
int 0x21
mov word ptr [record+4],ax
mov ax,0x3524
int 0x21
xor ax,ax
cmp bx,word ptr [before24]
jne vector_done
mov dx,es
cmp dx,word ptr [before24+2]
jne vector_done
inc ax
vector_done:
mov word ptr [record+6],ax
call count_sfts
mov word ptr [record+14],ax
mov ah,0x34
int 0x21
mov ax,word ptr es:[bx-1]
mov word ptr [record+10],ax
push cs
pop es
mov dx,offset good
mov bx,offset params
mov ax,0x4b00
int 0x21
jc failed
mov ah,0x4d
int 0x21
mov word ptr [record+8],ax
mov si,offset marker
mov cx,21
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,10
emit_done:
lodsb
out 0xe9,al
loop emit_done
stop:
jmp stop
failed:
mov si,offset failure
mov cx,10
jmp emit_done
marker: .ascii "ABRT!"
record: .space 16
before24: .long 0
params: .word 0,tail,0,0,0,0,0
tail: .byte 0,13
child: .asciz "ABCHILD.COM"
good: .asciz "GOOD.COM"
done: .ascii "ABORT DONE"
failure: .ascii "ABORT FAIL"
'''

def main():
 p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);p.add_argument('--followup',action='store_true')
 p.add_argument('--writable-parent',action='store_true');p.add_argument('--memory',action='store_true')
 p.add_argument('--default-prompt',action='store_true');a=p.parse_args();rows=[]
 assert not a.writable_parent or a.followup
 with tempfile.TemporaryDirectory(prefix='rename-abort-') as tmp:
  work=Path(tmp)
  def compile(name,text):
   (work/f'{name}.s').write_text(text)
   subprocess.run(['as','--32','-o',str(work/f'{name}.o'),str(work/f'{name}.s')],check=True)
   subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/f'{name}.com'),str(work/f'{name}.o')],check=True)
   return (work/f'{name}.com').read_bytes()
  old=old_parent();helper=old[old.index('count_sfts:\n'):old.index('before24: .long 0')]
  parent_source=PARENT+helper
  if a.followup:
   parent_source=parent_source.replace('mov si,offset marker\nmov cx,21', '''mov dx,offset follow_fail
mov ax,0x2524
int 0x21
push cs
pop es
mov dx,offset follow_source
mov di,offset follow_target
mov ah,0x56
int 0x21
mov word ptr [record+16],ax
pushf
pop dx
and dx,1
mov word ptr [record+18],dx
mov si,offset marker
mov cx,25''').replace('record: .space 16','record: .space 20')
   parent_source+='\nfollow_fail:\nmov al,3\niret\nfollow_source: .asciz "A:RO.DAT"\nfollow_target: .asciz "A:BAD.DAT"\n'
  if a.memory:
   base=20 if a.followup else 16
   parent_source=parent_source.replace('call count_sfts\nmov word ptr [record+12],ax',
       f'call memory_snapshot\nmov word ptr [record+{base}],ax\nmov word ptr [record+{base+2}],bx\ncall count_sfts\nmov word ptr [record+12],ax',1)
   parent_source=parent_source.replace('call count_sfts\nmov word ptr [record+14],ax',
       f'call count_sfts\nmov word ptr [record+14],ax\ncall memory_snapshot\nmov word ptr [record+{base+4}],ax\nmov word ptr [record+{base+6}],bx',1)
   parent_source=parent_source.replace(f'record: .space {base}',f'record: .space {base+8}')
   parent_source=parent_source.replace(f'mov si,offset marker\nmov cx,{base+5}',f'mov si,offset marker\nmov cx,{base+13}')
   parent_source+='''
memory_snapshot:
pusha
push es
mov bx,0xffff
mov ah,0x48
int 0x21
jnc failed
mov word ptr [memory_largest],bx
mov ah,0x52
int 0x21
mov ax,word ptr es:[bx-2]
xor dx,dx
mov cx,4096
memory_scan:
mov es,ax
cmp byte ptr es:[0],'M'
je memory_record
cmp byte ptr es:[0],'Z'
jne failed
memory_record:
cmp word ptr es:[1],0
jne memory_next
add dx,word ptr es:[3]
memory_next:
cmp byte ptr es:[0],'Z'
je memory_done
add ax,word ptr es:[3]
jc failed
inc ax
loop memory_scan
jmp failed
memory_done:
mov word ptr [memory_total],dx
pop es
popa
mov ax,word ptr [memory_largest]
mov bx,word ptr [memory_total]
ret
memory_largest: .word 0
memory_total: .word 0
'''
  parent=compile('parent',parent_source)
  for fcb in [False,True]:
   operation='mov dx,offset fcb\nmov ah,0x17' if fcb else 'mov dx,offset source\nmov di,offset target\nmov ah,0x56'
   child_source=f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset critical
mov ax,0x2524
int 0x21
push cs
pop es
{operation}
int 0x21
mov ax,0x4c77
int 0x21
critical:
mov al,2
iret
source: .asciz "B:LOCK.DAT"
target: .asciz "B:NEW.DAT"
fcb: .byte 2
.ascii "LOCK    DAT"
.space 5
.ascii "NEW     DAT"
.space 9
'''
   if a.default_prompt:
    child_source=child_source.replace('mov dx,offset critical\nmov ax,0x2524\nint 0x21\n','',1)
   child=compile('child',child_source)
   for native in [False,True]:
    source=a.package/'gpldos-boot.img' if native else ROOT/'images/pcdos2000/disk01.img'
    original=source.read_bytes();disk=Fat12(original)
    for name,data in [('ABPARENT.COM',parent),('ABCHILD.COM',child),('GOOD.COM',bytes.fromhex('b8074ccd21')),
       ('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nABPARENT.COM\r\n')]:disk.replace(name,data)
    if a.followup:
     disk.replace('RO.DAT',b'readonly fixture\r\n');v=Volume(disk.data)
     v.data[v.lookup('RO.DAT')['offset']+11]=1;disk.data=v.data
    image=work/'a.img';image.write_bytes(disk.data)
    v=Volume(blank((a.package/'boot.bin').read_bytes()));v.add_file('LOCK.DAT',b'O'*512,first_cluster=2)
    protected=bytes(v.data);second=work/'b.img';second.write_bytes(protected)
    screens=[]
    if a.default_prompt:
     from driverdefaultoracle import interactive_boot
     try:
      log,screens,queues=interactive_boot(image,b'ABORT DONE','A',mask=0x1d,
       extra_image=second,floppy_writable=a.writable_parent,
       prompt_text='Abort, Retry, Fail?',capture_final=True)
     except Exception as error:
      a.output.write_text(json.dumps(dict(status='probe failed',rows=rows,
       runtime='GPL-DOS' if native else 'PC DOS',api='FCB17' if fcb else 'AH56',failure=repr(error)),indent=2)+'\n')
      a.output.with_suffix('.failure-a.img').write_bytes(image.read_bytes())
      a.output.with_suffix('.failure-b.img').write_bytes(second.read_bytes())
      raise
    else:log=boot(image,b'ABORT DONE',extra_image=second,floppy_writable=a.writable_parent)
    start=log.index(b'ABRT!')+5;count=(10 if a.followup else 8)+(4 if a.memory else 0)
    words=list(struct.unpack('<'+'H'*count,log[start:start+count*2]))
    after=image.read_bytes();follow_name=None
    if a.writable_parent:
     old=Volume(disk.data).lookup('RO.DAT');changed=bytearray(disk.data)
     try:
      new=Volume(after).lookup('BAD.DAT');assert new==old
      changed[old['offset']:old['offset']+11]=b'BAD     DAT';follow_name='BAD.DAT'
     except FileNotFoundError:follow_name='RO.DAT'
     assert after==changed,'unexpected mutation beyond follow-up name'
    else:assert after==disk.data
    assert second.read_bytes()==protected and source.read_bytes()==original
    rows.append(dict(runtime='GPL-DOS' if native else 'PC DOS',api='FCB17' if fcb else 'AH56',words=words,followup=a.followup,writable_parent=a.writable_parent,follow_name=follow_name,memory=a.memory,default_prompt=a.default_prompt,screens=screens,
      source_sha256=hashlib.sha256(original).hexdigest(),parent_sha256=hashlib.sha256(parent).hexdigest(),child_sha256=hashlib.sha256(child).hexdigest()))
    print(rows[-1],flush=True)
    a.output.write_text(json.dumps(dict(status='observed',rows=rows,
      layout='termination AX/carry, second AX4D, vector restored, good child AX4D, critical/InDOS word, SFT counts before/after; optional follow-up AX/carry; optional largest/total free paragraphs before/after',
      limitations=['Readonly B: Abort only']+([] if a.default_prompt else ['No keyboard default prompt'])+
       ([] if a.memory else ['No memory leak accounting'])),indent=2)+'\n')
if __name__=='__main__':main()
