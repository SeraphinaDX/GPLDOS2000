# SPDX-License-Identifier: GPL-3.0-only
"""Identify DOS API active when native FORMAT/S hits injected target write fault."""
from pathlib import Path
import argparse,subprocess,json,hashlib,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 s=(ROOT/'build/format-system-data-fault-native-v1/launcher.s').read_text();s=s.replace('mov dx,offset utility\n','''mov ax,0x3521
int 0x21
mov word ptr [old21],bx
mov word ptr [old21+2],es
mov dx,offset trace21
mov ax,0x2521
int 0x21
push cs
pop es
mov dx,offset utility
''',1)
 s=s.replace('inc word ptr cs:[faults]\npopf\n','''inc word ptr cs:[faults]
push ax
mov al,'['
out 0xe9,al
mov al,'F'
out 0xe9,al
mov al,']'
out 0xe9,al
mov ax,word ptr cs:[last21]
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,word ptr cs:[last_ip]
out 0xe9,al
mov al,ah
out 0xe9,al
mov ax,word ptr cs:[last_cs]
out 0xe9,al
mov al,ah
out 0xe9,al
pop ax
popf
''',1)
 s+='''
trace21:
mov word ptr cs:[last21],ax
push bp
mov bp,sp
push ax
mov ax,word ptr ss:[bp+2]
mov word ptr cs:[last_ip],ax
mov ax,word ptr ss:[bp+4]
mov word ptr cs:[last_cs],ax
pop ax
pop bp
jmp far ptr cs:[old21]
old21:.long 0
last21:.word 0
last_ip:.word 0
last_cs:.word 0
''';(out/'launcher.s').write_text(s)
 subprocess.run(['as','--32',str(out/'launcher.s'),'-o',str(out/'launcher.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),str(out/'launcher.o'),'-o',str(out/'launcher.com')],check=True);d=Fat12((ROOT/'build/format-system-data-fault-native-v1/boot.img').read_bytes());d.replace('RUNFMT.COM',(out/'launcher.com').read_bytes());(out/'boot.img').write_bytes(d.data);(out/'manifest.json').write_text(json.dumps(dict(status='prepared',scope='Last INT21 AX logged at injected BIOS fault; entry MOV and far chain preserve caller registers/flags',launcher_sha256=hashlib.sha256((out/'launcher.com').read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':main()
