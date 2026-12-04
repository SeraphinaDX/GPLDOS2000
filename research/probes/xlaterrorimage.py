# SPDX-License-Identifier: GPL-3.0-only
"""Build a disposable missing-parent CREATE probe for the original error mapper."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def main():
    out=ROOT/'build/pcdos-xlat-error-image-v3';out.mkdir(exist_ok=False)
    assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
cld
mov dx,offset filename
xor cx,cx
mov ax,0x3c00
request:
int 0x21
returned:
pushf
pop bx
mov dx,0xe9
out dx,al
mov al,ah
out dx,al
mov ax,bx
out dx,al
mov al,ah
out dx,al
mov ax,0x4c00
int 0x21
filename:
.byte 0x41,0x3a,0x5c
.ascii "ZZZNONE"
.byte 0x5c
.asciz "X.X"
'''
    (out/'probe.s').write_text(assembly)
    subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
    base=ROOT/'build/pcdos-call5-high-profile-v3/probe.img'
    disk=Fat12(base.read_bytes());disk.replace('CALL5PR.COM',(out/'probe.com').read_bytes())
    (out/'probe.img').write_bytes(disk.data)
    symbols=subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True)
    (out/'symbols.txt').write_text(symbols)
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    (out/'manifest.json').write_text(json.dumps(dict(status='authored missing-parent CREATE image built',base_sha256=sha(base),image_sha256=sha(out/'probe.img'),probe_sha256=sha(out/'probe.com'),limitations=['Research-only disposable image; original binaries unchanged','Runtime capture needed to establish actual result']),indent=2)+'\n')
    print(symbols)

if __name__=='__main__':main()
