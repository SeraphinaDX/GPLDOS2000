# SPDX-License-Identifier: GPL-3.0-only
"""Observe the kernel's extended console-key switch with authored BIOS input."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

SCANS=[0x40,0x4d,0x3b,0x53,0x3c,0x3e,0x3d,0x3f,0x4b,0x52,0x41,0x42]
ASM=''' .intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
mov byte ptr [index],0
next_case:
pushf
cli
mov ax,0x40
mov es,ax
mov ax,es:[0x1a]
mov es:[0x1c],ax
popf
xor bx,bx
mov bl,byte ptr [index]
mov ch,byte ptr [scans+bx]
xor cl,cl
mov al,ch
out 0xe9,al
call stuff
mov cx,0x1c0d
call stuff
mov cx,0x1c0d
call stuff
mov cx,0x1c0d
call stuff
mov byte ptr [buffer+1],3
mov word ptr [buffer+2],0x4241
mov word ptr [buffer+4],0x0d43
mov dx,offset buffer
mov cx,0xa500
mov ah,0x0a
int 0x21
inc byte ptr [index]
cmp byte ptr [index],12
jb next_case
mov al,0x7e
out 0xe9,al
cli
halt:
hlt
jmp halt
stuff:
mov ah,0x05
int 0x16
test al,al
jnz failed
ret
failed:
mov al,0xff
out 0xe9,al
cli
jmp halt
index: .byte 0
scans: .byte 0x40,0x4d,0x3b,0x53,0x3c,0x3e,0x3d,0x3f,0x4b,0x52,0x41,0x42
buffer: .byte 16,3
.ascii "ABC\\r"
.space 16
'''


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(exist_ok=False)
    (out/'probe.s').write_text(ASM)
    subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
    source=ROOT/'images/pcdos2000/disk01.img';source_hash=sha(source)
    disk=Fat12(source.read_bytes())
    for name,data in [('KKEY.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nKKEY\r\n')]:disk.replace(name,data)
    image=out/'probe.img';image.write_bytes(disk.data)
    checkpoints=[dict(name=f'key-{scan:02x}',physical=0x476d,prefix_hex='2effa6dd46') for scan in SCANS]
    (out/'checkpoints.json').write_text(json.dumps(checkpoints,indent=2)+'\n')
    command=['python3',str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)]
    report=dict(status='running',source_image_sha256=source_hash,kernel_sha256=sha(ROOT/'IBMDOS.COM'),probe_sha256=sha(out/'probe.com'),command=command,incoming_probe_cx=0xa500)
    try:
        result=subprocess.run(command);report['returncode']=result.returncode;assert result.returncode==0
        capture=json.loads((out/'capture/manifest.json').read_text());assert capture['status']=='all declared boot checkpoints captured'
        rows=[]
        for scan,checkpoint in zip(SCANS,capture['checkpoints']):
            regs=checkpoint['registers'];ram=(out/'capture'/checkpoint['name']/'ram.bin').read_bytes();assert sha(out/'capture'/checkpoint['name']/'ram.bin')==checkpoint['ram_sha256']
            assert regs['cs']==6 and regs['eip']==0x470d
            assert regs['eax']&0xff==scan
            assert regs['ecx']>>8&0xff==0
            assert regs['ebp']&0xffff==regs['ecx']&0xffff
            selectors=ram[0x60+0x46cf:0x60+0x46dd]
            expected=13-selectors.index(scan) if scan in selectors else 0
            assert regs['ecx']&0xffff==expected*2
            target=struct.unpack_from('<H',ram,0x60+0x46dd+expected*2)[0]
            rows.append(dict(scan=scan,remaining_count=expected,cx=expected*2,bp=expected*2,target=target))
        assert sha(source)==source_hash
        report.update(status='all console dispatch cases observed',cases=rows,
                      capture_manifest_sha256=sha(out/'capture/manifest.json'),
                      limitations=['Standard console in one disposable boot profile; custom drivers and hooks remain unverified','Snapshots validate the selected switch slots, not the complete editing behavior or FLAGS effects of every handler'])
        print(json.dumps(rows,indent=2))
    except Exception as error:
        report.update(status='probe or validation failed; inspect retained artifacts',failure=repr(error));raise
    finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
