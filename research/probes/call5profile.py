# SPDX-License-Identifier: GPL-3.0-only
"""Run default CALL5 under a disposable DOS=HIGH/HIMEM/SETVER floppy profile."""
import argparse,hashlib,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--memory-observation',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
cld
mov ah,0x19
int 0x21
mov [drive],al
mov ax,0x4300
int 0x2f
mov [xms],al
mov si,offset begin
call text
mov al,[drive]
call emit_byte
mov al,[xms]
call emit_byte
mov si,5
mov cx,5
nextpsp:
lodsb
call emit_byte
loop nextpsp
xor ax,ax
mov es,ax
mov si,0x84
mov cx,4
nextvector:
mov al,es:[si]
inc si
call emit_byte
loop nextvector
mov si,offset callmark
call text
mov ax,0x1234
mov cx,0x3419
callsite:
call 5
returned:
mov [result],ax
mov [stack],sp
mov si,offset endmark
call text
mov si,offset result
mov cx,4
nextresult:
lodsb
call emit_byte
loop nextresult
mov si,offset done
call text
mov ax,0x4c00
int 0x21
text:
lodsb
or al,al
jz textdone
call emit_byte
jmp text
textdone:
ret
emit_byte:
push dx
mov dx,0xe9
out dx,al
pop dx
ret
begin: .asciz "C5BEGIN"
callmark: .asciz "C5CALL"
endmark: .asciz "C5RETURN"
done: .asciz "C5DONE"
drive: .byte 0
xms: .byte 0
result: .word 0
stack: .word 0
'''
 if a.memory_observation:
  assembly=assembly.replace('mov si,offset callmark', '''mov ax,cs
call emit_byte
mov al,ah
call emit_byte
xor ax,ax
mov es,ax
mov si,0xc0
mov cx,5
readlow:
mov al,es:[si]
inc si
call emit_byte
loop readlow
mov ax,0xffff
mov es,ax
mov si,0xd0
mov cx,5
readhigh:
mov al,es:[si]
inc si
call emit_byte
loop readhigh
mov si,offset callmark''')
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source);disk=Fat12(source.read_bytes());config=b'FILES=30\r\nBUFFERS=10\r\nDOS=HIGH\r\nDEVICE=A:\\HIMEM.SYS\r\nDEVICE=A:\\SETVER.EXE\r\n';files=[('HIMEM.SYS',(ROOT/'DOS/HIMEM.SYS').read_bytes()),('SETVER.EXE',(ROOT/'DOS/SETVER.EXE').read_bytes()),('CALL5PR.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',config),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCALL5PR\r\n')]
 for name,data in files:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);(out/'CONFIG.SYS').write_bytes(config);log=out/'debug.bin';cmd=['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor','none','-no-reboot','-boot','a','-drive',f'file={image},format=raw,if=floppy,index=0,readonly=off','-debugcon',f'file:{log}']
 with (out/'qemu-stderr.log').open('w') as err:
  process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=err)
  try:
   deadline=time.monotonic()+25
   while process.poll() is None and time.monotonic()<deadline:
    data=log.read_bytes() if log.exists() else b''
    if b'C5DONE' in data:break
    time.sleep(.05)
  finally:
   process.terminate()
   try:process.wait(timeout=5)
   except subprocess.TimeoutExpired:process.kill();process.wait()
 data=log.read_bytes() if log.exists() else b'';assert sha(source)==source_hash
 report=dict(status='configured CALL5 profile observed; outcome pending review',source_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=source_hash,probe_sha256=sha(out/'probe.com'),config_sha256=sha(out/'CONFIG.SYS'),drivers={name:hashlib.sha256(content).hexdigest() for name,content in files[:2]},qemu_command=cmd,debug_sha256=sha(log),debug_hex=data.hex(),limitations=['Supplied configuration paths adapted from C:\\DOS to floppy root A:\\','One configured primary-shell boot; markers establish probe state, not every driver startup message','Default PSP pointer left unchanged'])
 if b'C5BEGIN' in data:
  start=data.index(b'C5BEGIN')+7;state=data[start:start+(23 if a.memory_observation else 11)];assert len(state)==(23 if a.memory_observation else 11);report.update(expected_drive=state[0],xms_install_al=state[1],psp_call5_hex=state[2:7].hex(),int21_vector_hex=state[7:11].hex())
 if a.memory_observation and b'C5BEGIN' in data:
  report.update(caller_cs=int.from_bytes(state[11:13],'little'),low_trampoline_hex=state[13:18].hex(),high_destination_hex=state[18:23].hex())
 if b'C5RETURN' in data:
  start=data.index(b'C5RETURN')+8;result=data[start:start+4];assert len(result)==4;report.update(returned_ax=int.from_bytes(result[:2],'little'),returned_sp=int.from_bytes(result[2:],'little'))
 if b'C5DONE' in data:
  assert report['returned_ax']&255==report['expected_drive'] and report['returned_sp']==65534;report['status']='default CALL5 returns under DOS=HIGH/HIMEM profile'
 else:report['status']='configured CALL5 did not complete within observation window'
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status']);print({k:report[k] for k in ('expected_drive','xms_install_al','psp_call5_hex','int21_vector_hex','returned_ax','returned_sp') if k in report})
if __name__=='__main__':main()
