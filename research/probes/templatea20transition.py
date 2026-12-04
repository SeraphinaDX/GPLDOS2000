# SPDX-License-Identifier: GPL-3.0-only
"""Calibrate an authored frame that calls the original XMS helper then INT21."""
import argparse,hashlib,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
cld
mov dx,0xe9
mov ax,cs
out dx,al
mov al,ah
out dx,al
before_disable:
push cs
push offset disabled
push 0x1115
ljmp 0xee,0x1157
disabled:
mov ax,0x1900
before_dos:
int 0x21
returned:
mov dx,0xe9
out dx,al
mov al,ah
out dx,al
mov ax,sp
out dx,al
mov al,ah
out dx,al
mov al,0x4f
out dx,al
mov al,0x4b
out dx,al
mov ax,0x4c00
int 0x21
'''
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 base=ROOT/'build/pcdos-call5-high-profile-v3/probe.img';disk=Fat12(base.read_bytes());disk.replace('CALL5PR.COM',(out/'probe.com').read_bytes());image=out/'probe.img';image.write_bytes(disk.data);log=out/'debug.bin';cmd=['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor','none','-no-reboot','-boot','a','-drive',f'file={image},format=raw,if=floppy,index=0','-debugcon',f'file:{log}']
 with (out/'stderr.log').open('w') as err:
  process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=err)
  try:
   deadline=time.monotonic()+15
   while process.poll() is None and time.monotonic()<deadline:
    data=log.read_bytes() if log.exists() else b''
    if len(data)>=8 and data[-2:]==b'OK':break
    time.sleep(.05)
  finally:
   process.terminate()
   try:process.wait(timeout=5)
   except subprocess.TimeoutExpired:process.kill();process.wait()
 data=log.read_bytes() if log.exists() else b'';report=dict(status='authored XMS-helper transition observation incomplete',source_sha256=sha(ROOT/'IBMDOS.COM'),base_image_sha256=sha(base),probe_sha256=sha(out/'probe.com'),qemu_command=cmd,debug_hex=data.hex(),limitations=['Original near helper entered through an authored near/far frame; not an original kernel caller','AH6 effect and alternate helper branch require checkpoint observations','Research execution only, not clone source'])
 if len(data)==8 and data[-2:]==b'OK':
  assert int.from_bytes(data[4:6],'little')==0xfffe and data[2]==0;report.update(status='authored XMS-helper bridge and subsequent INT21 returned',caller_cs=int.from_bytes(data[:2],'little'),returned_ax=int.from_bytes(data[2:4],'little'),returned_sp=int.from_bytes(data[4:6],'little'))
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status']);print(report['debug_hex'])
if __name__=='__main__':main()
