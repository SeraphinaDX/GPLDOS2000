# SPDX-License-Identifier: GPL-3.0-only
"""Read files on prototype-formatted disks from fresh DOS boots."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
from reference import Fat12
from boot import boot
ASM=r'''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset name
mov ax,0x3d00
int 0x21
jc fail
mov bx,ax
mov dx,offset buffer
mov cx,17
mov ah,0x3f
int 0x21
jc fail
cmp ax,16
jne fail
mov ah,0x3e
int 0x21
jc fail
push cs
pop es
mov si,offset expected
mov di,offset buffer
mov cx,16
cld
repe cmpsb
jne fail
mov si,offset marker
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
fail:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
name: .asciz "B:\\CHECK.TXT"
expected: .ascii "GPL-DOS FORMAT\r\n"
buffer: .space 17
marker: .asciz "FORMATTED DISK REBOOT PASS"
'''
def main():
 candidate=ROOT/'build/candidates/filesystem-geometry';output=ROOT/'build/format-utility-reboot';assert not output.exists();output.mkdir();records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-format-reboot-') as temp:
  work=pathlib.Path(temp);(work/'probe.s').write_text(ASM);subprocess.run(['as','--32','-o',str(work/'probe.o'),str(work/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'probe.com'),str(work/'probe.o')],check=True)
  for mode in ['quick','full']:
   for runtime,path in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPLDOS',candidate/'build/gpldos.img')]:
    saved=ROOT/'build/format-utility-fileio'/(runtime.replace(' ','').lower()+'-'+mode+'.img');data=saved.read_bytes();target=work/'b.img';target.write_bytes(data);source=path.read_bytes();disk=Fat12(source);disk.replace('RBTEST.COM',(work/'probe.com').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nRBTEST.COM\r\n');image=work/'a.img';image.write_bytes(disk.data)
    boot(image,b'FORMATTED DISK REBOOT PASS' if runtime=='PC DOS' else b'A> ',[] if runtime=='PC DOS' else [('rbtest',b'FORMATTED DISK REBOOT PASS')],extra_image=target,floppy_writable=True,command_timeout=60);assert target.read_bytes()==data and saved.read_bytes()==data and path.read_bytes()==source;records.append(dict(runtime=runtime,mode=mode,formatted_disk_sha256=hashlib.sha256(data).hexdigest()));print(records[-1],flush=True)
 (output/'validation.json').write_text(json.dumps(dict(status='passed',records=records,scope='Fresh DOS boots read correct16-byte file and EOF from saved quick/full formatted floppies; targets read-only and whole-byte unchanged. Not booting non-system disk itself.'),indent=2)+'\n')
if __name__=='__main__':main()
