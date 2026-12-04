# SPDX-License-Identifier: GPL-3.0-only
"""Observe complete native FORMAT with a boot-sector BIOS write fault."""
from pathlib import Path
import argparse,json,hashlib,struct,subprocess,sys,re
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot
from voldata import Volume

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--fail-count',type=int,default=-1);p.add_argument('--sector',type=int,default=63);p.add_argument('--input',type=Path,default=ROOT/'build/fixed-fat-boundary-v1-corrected-fixtures/4085-fat16-input.img');p.add_argument('--tail',default=' C: /Q /U /AUTOTEST');p.add_argument('--timeout',type=int,default=45);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assert a.fail_count>=-1 and 0<=a.sector<100*16*63
 cylinder,rem=divmod(a.sector,16*63);head,sector=divmod(rem,63);chs=((cylinder&255)<<8)|(sector+1)|((cylinder>>2)&0xc0)
 source=(ROOT/'build/fat4085-format-native-reference/launcher.s').read_text()
 tail=a.tail.encode('ascii');assert len(tail)<127
 source,n=re.subn(r'tail: \.byte [0-9]+\n\.byte [^\n]+','tail: .byte '+str(len(tail))+'\n.byte '+','.join(str(c) for c in tail+b'\r'),source);assert n==1
 source=source.replace('mov dx,offset utility\n','mov ax,0x3513\nint 0x21\nmov word ptr [old13],bx\nmov word ptr [old13+2],es\nmov dx,offset fault13\nmov ax,0x2513\nint 0x21\npush cs\npop es\nmov dx,offset utility\n',1)
 source=source.replace('mov si,offset marker\n','''push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
mov dx,offset fault_name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset faults
mov cx,4
mov ah,0x40
int 0x21
mov ah,0x3e
int 0x21
mov si,offset marker
''',1)
 source+='''
fault13:
pushf
cmp dl,0x80
jne chain13
cmp ah,3
jne chain13
cmp cx,CHS_WORD
jne chain13
cmp dh,HEAD_BYTE
jne chain13
inc word ptr cs:[matches]
LIMIT_CHECK
inc word ptr cs:[faults]
popf
mov ah,0x10
stc
retf 2
chain13:
popf
jmp far ptr cs:[old13]
old13:.long 0
faults:.word 0
matches:.word 0
fault_name:.asciz "FFAULT.BIN"
'''
 source=source.replace('CHS_WORD',str(chs)).replace('HEAD_BYTE',str(head)).replace('LIMIT_CHECK',('cmp word ptr cs:[faults],%d\njae chain13'%a.fail_count) if a.fail_count>=0 else '')
 (out/'launcher.s').write_text(source);subprocess.run(['as','--32',str(out/'launcher.s'),'-o',str(out/'launcher.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),str(out/'launcher.o'),'-o',str(out/'launcher.com')],check=True)
 media=ROOT/'images/pcdos2000/disk01.img';original=media.read_bytes();disk=Fat12(original)
 for n,b in [('FORMAT.COM',(ROOT/'DOS/FORMAT.COM').read_bytes()),('RUNFMT.COM',(out/'launcher.com').read_bytes()),('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRUNFMT.COM\r\n')]:disk.replace(n,b)
 image=out/'boot.img';image.write_bytes(disk.data);before=a.input.read_bytes();hard=out/'target.img';hard.write_bytes(before)
 report=dict(status='running',source_sha256=hashlib.sha256((ROOT/'DOS/FORMAT.COM').read_bytes()).hexdigest(),input_sha256=hashlib.sha256(before).hexdigest(),media_sha256=hashlib.sha256(original).hexdigest(),fault='BIOS AH03 drive80 selected CHS write, AH10 CF1',fault_sector=a.sector,fail_limit=a.fail_count,tail=a.tail)
 def save():(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
 def capture_prompt(proc):
  assert 'QMP' in json.loads(proc.stdout.readline())
  def request(execute,args=None):
   m=dict(execute=execute)
   if args is not None:m['arguments']=args
   proc.stdin.write(json.dumps(m).encode()+b'\n');proc.stdin.flush()
   while True:
    r=json.loads(proc.stdout.readline())
    if 'error' in r:raise AssertionError(r)
    if 'return' in r:return
  request('qmp_capabilities');raw=out/'timeout-vga.bin';request('human-monitor-command',{'command-line':f'pmemsave 0xb8000 4000 "{raw}"'});chars=raw.read_bytes()[::2];(out/'timeout-screen.txt').write_text('\n'.join(chars[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n')
 save()
 try:
  log=boot(image,b'NATIVE FORMAT DONE',floppy_writable=True,hard_disk=hard,hard_disk_readonly=False,hard_disk_geometry=(100,16,63),startup_timeout=a.timeout,on_failure=capture_prompt);(out/'console.bin').write_bytes(log);v=Volume(image.read_bytes());result=v.read_file('FRES.BIN');faults,matches=struct.unpack('<2H',v.read_file('FFAULT.BIN'));screen=v.read_file('FDSTAT.TXT');(out/'screen.txt').write_text('\n'.join(screen[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n');after=hard.read_bytes();changed=[i for i in range(len(before)//512) if before[i*512:(i+1)*512]!=after[i*512:(i+1)*512]]
  assert media.read_bytes()==original
  report.update(status='observed',input_path=str(a.input),exit_words=list(struct.unpack('<3H',result)),faults=faults,matching_writes=matches,changed_sectors=changed,output_sha256=hashlib.sha256(after).hexdigest(),limitations=['One selected fixed-volume quick-format fixture and BIOS starting-CHS fault location; no broad recovery claim']);save();print(json.dumps(report))
 except Exception as e:report.update(status='failed',error=repr(e));save();raise
if __name__=='__main__':main()
