# SPDX-License-Identifier: GPL-3.0-only
"""Read-only boot observation of a native FORMAT/S disk using QEMU snapshot."""
from pathlib import Path
import argparse,subprocess,time,json,hashlib,os

def main():
 p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--partition-bootstrap',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);before=a.input.read_bytes();disk=a.input.resolve()
 if a.partition_bootstrap:
  source='''.intel_syntax noprefix
.code16
.global _start
_start:
cli
xor ax,ax
mov ds,ax
mov es,ax
mov ss,ax
mov sp,0x7c00
sti
cld
mov si,0x7c00
mov di,0x600
mov cx,256
rep movsw
ljmp 0,0x600+(relocated-_start)
relocated:
mov bx,0x7c00
mov ax,0x0201
mov cx,1
mov dx,0x0180
int 0x13
jc stopped
ljmp 0,0x7c00
stopped:
cli
hlt
jmp stopped
'''
  (out/'bootstrap.s').write_text(source);subprocess.run(['as','--32',str(out/'bootstrap.s'),'-o',str(out/'bootstrap.o')],check=True);subprocess.run(['ld','-m','elf_i386','-Ttext','0x7c00',str(out/'bootstrap.o'),'-o',str(out/'bootstrap.elf')],check=True);subprocess.run(['objcopy','-O','binary','-j','.text',str(out/'bootstrap.elf'),str(out/'bootstrap.bin')],check=True);shim=(out/'bootstrap.bin').read_bytes();assert len(shim)<440;copy=bytearray(before);copy[:440]=shim+bytes(440-len(shim));disk=out/'bootstrap.img';disk.write_bytes(copy)
 cmd=['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor','none','-no-reboot','-boot','c','-snapshot','-qmp','stdio','-drive',f'file={disk},format=raw,if=ide,index=0','-global','ide-hd.cyls=100','-global','ide-hd.heads=16','-global','ide-hd.secs=63','-global','ide-hd.bios-chs-trans=none'];proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=dict(os.environ,TMPDIR=str(out)));screen='';found=False
 try:
  assert 'QMP' in json.loads(proc.stdout.readline())
  def request(execute,args=None):
   m=dict(execute=execute)
   if args is not None:m['arguments']=args
   proc.stdin.write(json.dumps(m).encode()+b'\n');proc.stdin.flush()
   while True:
    r=json.loads(proc.stdout.readline())
    if 'error' in r:raise AssertionError(r)
    if 'return' in r:return r['return']
  request('qmp_capabilities');until=time.monotonic()+20
  while time.monotonic()<until:
   assert proc.poll() is None;raw=out/'vga.bin';request('human-monitor-command',{'command-line':f'pmemsave 0xb8000 4000 "{raw}"'});chars=raw.read_bytes()[::2];screen='\n'.join(chars[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n'
   if 'Enter new date' in screen or 'C:\\>' in screen:found=True;break
   time.sleep(.2)
 finally:
  proc.terminate();_,errors=proc.communicate(timeout=5);(out/'stderr.txt').write_bytes(errors)
 (out/'screen.txt').write_text(screen);assert a.input.read_bytes()==before;(out/'manifest.json').write_text(json.dumps(dict(status='native command startup observed' if found else 'boot observation incomplete',input_sha256=hashlib.sha256(before).hexdigest(),command=cmd,partition_bootstrap=a.partition_bootstrap,source_image_unchanged=True,limitations=['Snapshot boot only; no application or peripheral compatibility claim','Optional original test shim supplies MBR code absent from fixture; FORMAT output stays untouched']),indent=2)+'\n');print(screen)
 if not found:raise SystemExit(1)
if __name__=='__main__':main()
