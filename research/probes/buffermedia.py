# SPDX-License-Identifier: GPL-3.0-only
"""Swap writable B: after a buffered overwrite and inspect close side effects."""
import pathlib,sys,tempfile,subprocess,time,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
from reference import Fat12
from voldata import Volume
from mkvol import blank
DISTINCT='--distinct-serial' in sys.argv
DRIVER='--driver-check' in sys.argv
SETTLE=3 if '--settle' in sys.argv else 0
REOPEN='--reopen' in sys.argv
ASM=r'''.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
mov dx,offset critical
mov ax,0x2524
int 0x21
mov dx,offset name
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
mov bx,ax
mov dx,offset payload
mov cx,1
mov ah,0x40
int 0x21
jc failed
cmp ax,1
jne failed
mov si,offset swap
call emit
xor ah,ah
int 0x16
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
call record
mov si,offset done
call emit
cli
hlt
failed:
mov si,offset fail
call emit
cli
hlt
emit:
lodsb
test al,al
jz emitted
out 0xe9,al
jmp emit
emitted:
ret
record:
pushf
pusha
mov bp,sp
mov dx,ax
call hex
mov dx,word ptr ss:[bp+16]
and dx,1
call hex
mov dx,word ptr [calls]
call hex
mov dx,word ptr [critax]
call hex
mov dx,word ptr [critdi]
call hex
xor bx,bx
mov ax,0x5900
int 0x21
mov dx,ax
call hex
mov dx,bx
call hex
mov dx,cx
call hex
mov al,10
out 0xe9,al
popa
popf
ret
hex:
mov cx,4
hexloop:
rol dx,4
mov al,dl
and al,15
add al,'0'
cmp al,'9'
jbe outchar
add al,7
outchar:
out 0xe9,al
loop hexloop
ret
critical:
inc word ptr cs:[calls]
mov word ptr cs:[critax],ax
mov word ptr cs:[critdi],di
mov al,3
iret
handle: .word 0
calls: .word 0
critax: .word 0
critdi: .word 0
name: .asciz "B:\\TEST.DAT"
payload: .byte 0xcc
swap: .asciz "DBUF SWAP\n"
done: .asciz "DBUF DONE\n"
fail: .asciz "DBUF FAIL\n"
'''
def run(native,kernel,tmp,program):
 source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes();disk=Fat12(original)
 disk.replace('DBM.COM',program);disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nDBM\r\n')
 if native:disk.replace('KERNEL.SYS',kernel.read_bytes())
 paths=[tmp/(('native' if native else 'reference')+s) for s in ['-a.img','-old.img','-new.img','-console.log']];a,b,new,log=paths;a.write_bytes(disk.data)
 oldv=Volume(blank((ROOT/'build/boot.bin').read_bytes()));oldv.add_file('TEST.DAT',b'O'*1024,first_cluster=2);newv=Volume(blank((ROOT/'build/boot.bin').read_bytes()));newv.add_file('TEST.DAT',b'N'*1024,first_cluster=8)
 if DISTINCT:
  oldv.data[39:43]=(0x11112222).to_bytes(4,'little');newv.data[39:43]=(0x33334444).to_bytes(4,'little')
 b.write_bytes(oldv.data);new.write_bytes(newv.data)
 proc=subprocess.Popen(['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor','none','-no-reboot','-boot','a','-qmp','stdio','-debugcon','file:'+str(log),'-drive',f'file={a},format=raw,if=floppy,index=0,readonly=on','-drive',f'file={b},format=raw,if=floppy,index=1,id=swapmedia,readonly=off'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 def request(cmd,args=None):
  obj={'execute':cmd}
  if args is not None:obj['arguments']=args
  proc.stdin.write(json.dumps(obj).encode()+b'\n');proc.stdin.flush()
  while True:
   reply=json.loads(proc.stdout.readline());assert 'error' not in reply,reply
   if 'return' in reply:return reply['return']
 def wait(marker):
  until=time.monotonic()+15
  while time.monotonic()<until:
   out=log.read_bytes() if log.exists() else b''
   assert b'DBUF FAIL' not in out,out
   if marker in out:return out
   assert proc.poll() is None
   time.sleep(.03)
  raise AssertionError((marker,out))
 try:
  json.loads(proc.stdout.readline());request('qmp_capabilities')
  if native:
   wait(b'A> ')
   for key in ['d','b','m','ret']:request('human-monitor-command',{'command-line':'sendkey '+key+' 1'});time.sleep(.04)
  wait(b'DBUF SWAP');request('blockdev-change-medium',{'device':'swapmedia','filename':str(new),'format':'raw','read-only-mode':'read-write','force':True})
  if SETTLE:time.sleep(SETTLE)
  request('human-monitor-command',{'command-line':'sendkey spc 1'});out=wait(b'DBUF DONE')
 finally:
  proc.terminate();_,err=proc.communicate(timeout=5);assert proc.returncode in (0,-15),err
 assert a.read_bytes()==disk.data and source.read_bytes()==original
 prefix='native' if native else 'reference';save=ROOT/'build'/('buffermedia-'+prefix+'.log');save.write_bytes(out)
 post=new.read_bytes();changed=[s for s in range(newv.sectors) if post[s*512:(s+1)*512]!=newv.data[s*512:(s+1)*512]]
 (ROOT/'build'/('buffermedia-'+prefix+'-replacement.img')).write_bytes(post)
 view=Volume(post)
 try:file_prefix=view.read_file('TEST.DAT')[:16].hex();read_error=None
 except (AssertionError,FileNotFoundError) as e:file_prefix=None;read_error=type(e).__name__
 entry=view.lookup('TEST.DAT')
 return {'replacement_entry':entry,'replacement_read_error':read_error,'replacement_first_fat':view.get(entry['cluster']) if entry['cluster'] else None,'reopen_after_swap':REOPEN,'settle_seconds':SETTLE,'driver_media_check':DRIVER,'distinct_serials':DISTINCT,'native':native,'console':out.decode('ascii'),'old_unchanged':b.read_bytes()==oldv.data,'replacement_unchanged':post==newv.data,'changed_sectors':changed,'replacement_test_prefix':file_prefix,'kernel_sha256':hashlib.sha256(kernel.read_bytes()).hexdigest() if native else None,'program_sha256':hashlib.sha256(program).hexdigest(),'source_sha256':hashlib.sha256(original).hexdigest()}
def main():
 kernel=pathlib.Path(sys.argv[1]).resolve();rows=[]
 query='--media-check' in sys.argv
 assembly=ASM.replace('mov bx,word ptr [handle]\nmov ah,0x3e','mov dl,2\nmov ah,0x32\nint 0x21\npush cs\npop ds\nmov bx,word ptr [handle]\nmov ah,0x3e',1) if query else ASM
 if REOPEN:
  assembly=assembly.replace('mov bx,word ptr [handle]\nmov ah,0x3e','mov dx,offset name\nmov ax,0x3d00\nint 0x21\npushf\npush ax\ncall record\npop bx\npopf\njc media_reopen_failed\nmov ah,0x3e\nint 0x21\nmedia_reopen_failed:\nmov bx,word ptr [handle]\nmov ah,0x3e',1)
 if DRIVER:
  assembly=assembly.replace('_start:\n','_start:\n'+'mov ah,0x30\nint 0x21\ncmp al,4\njb driver_version_ready\nmov byte ptr [driver_dpb_offset],19\ndriver_version_ready:\nmov dl,2\nmov ah,0x32\nint 0x21\nmov ax,ds\nmov es,ax\npush cs\npop ds\nmov al,byte ptr es:[bx+1]\nmov byte ptr [media_packet+1],al\nmovzx ax,byte ptr [driver_dpb_offset]\nadd bx,ax\nles di,dword ptr es:[bx]\nmov ax,es\nmov word ptr [media_strategy+2],ax\nmov word ptr [media_interrupt+2],ax\nmov ax,word ptr es:[di+6]\nmov word ptr [media_strategy],ax\nmov ax,word ptr es:[di+8]\nmov word ptr [media_interrupt],ax\n',1).replace('mov bx,word ptr [handle]\nmov ah,0x3e',"push cs\npop es\nmov bx,offset media_packet\nlcall [media_strategy]\nlcall [media_interrupt]\nmov al,'M'\nout 0xe9,al\nmov dx,word ptr [media_packet+3]\ncall hex\nmovzx dx,byte ptr [media_packet+14]\ncall hex\nmov al,10\nout 0xe9,al\nmov bx,word ptr [handle]\nmov ah,0x3e",1)+'\ndriver_dpb_offset: .byte 18\nmedia_strategy: .long 0\nmedia_interrupt: .long 0\nmedia_packet: .byte 15,1,1\n.space 10\n.byte 0xf0,0\n'
 with tempfile.TemporaryDirectory(prefix='gpldos-buffer-media-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(assembly);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);program=(tmp/'p.com').read_bytes()
  for native in [False,True]:rows.append(run(native,kernel,tmp,program));print(json.dumps(rows[-1]),flush=True)
 (ROOT/'build'/('buffermedia-'+('reopen-' if REOPEN else '')+('settled-' if SETTLE else '')+('driver-' if DRIVER else '')+('distinct-' if DISTINCT else '')+('query-' if query else '')+'results.json')).write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
