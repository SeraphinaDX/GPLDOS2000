# SPDX-License-Identifier: GPL-3.0-only
"""Capture actual /P prompt placement and continuation with one explicit key."""
import hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
from commandmatrix import ROOT,launcher
from commanddirreference import finalize
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from shelllookup import entry,program
from voldata import Volume
HOOK='''
writer:
pushf
pusha
cmp ah,0x40
jne writer_char
cmp bx,2
ja writer_chain
mov si,dx
jcxz writer_chain
writer_bytes:
lodsb
out 0xe9,al
loop writer_bytes
jmp writer_chain
writer_char:
cmp ah,2
jne writer_string
mov al,dl
out 0xe9,al
jmp writer_chain
writer_string:
cmp ah,9
jne writer_chain
mov si,dx
writer_dollar:
lodsb
cmp al,'$'
je writer_chain
out 0xe9,al
jmp writer_dollar
writer_chain:
popa
popf
ljmp cs:[old21]
old21: .long 0
'''
def main():
 clone='--clone' in sys.argv;gpl='--gpldos' in sys.argv;source=ROOT/('build/bootfloppy/gpldos-boot.img' if gpl else 'images/pcdos2000/disk01.img');before=source.read_bytes();disk=Fat12(before)
 if not gpl:disk.replace('SETUP1.OVL',b'');disk.replace('SETUP2.OVL',b'')
 disk.replace('GPLCMD.COM',(ROOT/'build/command.com').read_bytes());target='GPLCMD.COM' if clone else 'COMMAND.COM';disk.replace('PAGEDIR',bytes(1024));pos=entry(disk,'PAGEDIR');first=struct.unpack_from('<H',disk.data,pos+26)[0];disk.data[pos+11]=16;struct.pack_into('<I',disk.data,pos+28,0);clusters=[first,disk.get(first)]
 for i in range(27):
  p=(clusters[i//16]+31)*512+(i%16)*32
  name=('.' if i==0 else '..') if i<2 else f'F{i-2:02}.DAT';base,_,ext=name.partition('.') if i>=2 else (name,'','');disk.data[p:p+11]=((f'{base:8}{ext:3}').encode() if i>=2 else name.encode().ljust(11,b' '));disk.data[p+11]=16 if i<2 else 32;struct.pack_into('<HHH',disk.data,p+22,0x645c,0x5822,first if i==0 else 0)
 disk.replace('I0.BAT',b'@ECHO OFF\r\nDIR PAGEDIR /P\r\n');disk.replace('DONE.COM',program('PAGER DONE'));disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPAGE.COM\r\nDONE.COM\r\n');disk.replace('CONFIG.SYS',b'FILES=40\r\n')
 asm=launcher(target,0).replace('mov bx,1\nmov ah,0x45', '''mov ax,0x3521
int 0x21
mov word ptr [old21],bx
mov word ptr [old21+2],es
mov dx,offset writer
mov ax,0x2521
int 0x21
mov bx,1
mov ah,0x45''',1).replace('mov word ptr [status],ax\n', '''mov word ptr [status],ax
push ds
lds dx,dword ptr [old21]
mov ax,0x2521
int 0x21
pop ds
''',1)+HOOK
 with tempfile.TemporaryDirectory(prefix='gpldos-dir-page-') as temp:
  work=Path(temp);(work/'page.s').write_text(asm);subprocess.run(['as','--32',str(work/'page.s'),'-o',str(work/'page.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'page.com'),str(work/'page.o')],check=True);disk.replace('PAGE.COM',(work/'page.com').read_bytes());finalize(disk);image=work/'a.img';image.write_bytes(disk.data)
  log=boot(image,b'Press any key',commands=[(' ',b'PAGER DONE')],command_terminator=None,command_prompt_suffix=None,floppy_writable=True,startup_timeout=15,command_timeout=15);v=Volume(image.read_bytes());output=v.read_file('O0.TXT');screen=v.read_file('V0.TXT');status=v.read_file('S0.BIN');assert len(screen)==2000 and len(status)==2
 assert source.read_bytes()==before
 report=dict(status='observed',runtime='GPL-DOS' if gpl else 'PC DOS',executed_command_sha256=hashlib.sha256((ROOT/'build/command.com' if clone else ROOT/'COMMAND.COM').read_bytes()).hexdigest(),output_hex=output.hex(),screen=screen.decode('cp437'),exec_status=struct.unpack('<H',status)[0],console=log.decode(errors='replace'),assembly=asm,explicit_keys=['space'])
 suffix='reference' if not clone else ('clone-gpldos' if gpl else 'clone-native');(ROOT/f'build/dir-page-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n');print(repr(output));print(log.decode(errors='replace'))
if __name__=='__main__':main()
