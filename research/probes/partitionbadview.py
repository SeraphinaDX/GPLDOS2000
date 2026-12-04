# SPDX-License-Identifier: GPL-3.0-only
"""Capture native/clone API results on the existing malformed-primary fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from partitions import disk_image,blank

ASM=r'''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset critical
mov ax,0x2524
int 0x21
mov dl,3
mov ah,0x36
int 0x21
mov word ptr [record],ax
mov word ptr [record+2],bx
mov word ptr [record+4],cx
mov word ptr [record+6],dx
pushf
pop word ptr [record+8]
mov dx,offset target
mov ax,0x3d00
int 0x21
mov word ptr [record+10],ax
pushf
pop word ptr [record+12]
jc save
mov bx,ax
mov ah,0x3e
int 0x21
save:
mov dx,offset filename
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset record
mov cx,16
mov ah,0x40
int 0x21
jc fail
cmp ax,16
jne fail
mov ah,0x3e
int 0x21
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
critical:
inc word ptr cs:[record+14]
mov al,3
iret
target: .asciz "C:\KEEP.DAT"
filename: .asciz "PRES.BIN"
marker: .asciz "PARTITION VIEW DONE"
record: .space 16
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(exist_ok=False)
    rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-partition-view-') as temp:
        w=Path(temp);(args.output/'probe.s').write_text(ASM)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(args.output/'probe.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        probe=(w/'p.com').read_bytes()
        for case in ['signature','empty','type0e','type83','bootflag','startzero','sizezero','overflow','short','bpb']:
            data=disk_image(blank((ROOT/'build/boot.bin').read_bytes(),24),63,6,0)
            if case=='signature':data[510]=0
            elif case=='empty':data[446:510]=bytes(64)
            elif case=='type0e':data[450]=0x0e
            elif case=='type83':data[450]=0x83
            elif case=='bootflag':data[446]=0x81
            elif case=='startzero':struct.pack_into('<I',data,454,0)
            elif case=='sizezero':struct.pack_into('<I',data,458,0)
            elif case=='overflow':struct.pack_into('<I',data,454,0xfffffff0)
            elif case=='short':struct.pack_into('<I',data,458,100)
            elif case=='bpb':struct.pack_into('<H',data,63*512+11,1024)
            before=bytes(data)
            for runtime,path in [('pcdos',ROOT/'images/pcdos2000/disk01.img'),('gpldos',args.image)]:
                original=path.read_bytes();disk=Fat12(original)
                for name,payload in [('PVIEW.COM',probe),('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPVIEW.COM\r\n')]:disk.replace(name,payload)
                image=w/'a.img';image.write_bytes(disk.data);hard=w/'c.img';hard.write_bytes(before)
                console=boot(image,b'PARTITION VIEW DONE' if runtime=='pcdos' else b'A> ',[] if runtime=='pcdos' else [('pview',b'PARTITION VIEW DONE')],floppy_writable=True,hard_disk=hard,hard_disk_readonly=False,startup_timeout=30)
                result=Volume(image.read_bytes()).read_file('PRES.BIN');words=struct.unpack('<8H',result)
                assert hard.read_bytes()==before and path.read_bytes()==original
                stem=case+'-'+runtime;(args.output/(stem+'.bin')).write_bytes(result);(args.output/(stem+'-console.bin')).write_bytes(console)
                row=dict(case=case,runtime=runtime,words=words,space_query_rejected=words[0]==0xffff,open_carry=words[6]&1,critical_calls=words[7],input_sha256=hashlib.sha256(before).hexdigest(),hard_disk_unchanged=True)
                rows.append(row);print(case,runtime,words,flush=True)
            (args.output/'manifest.json').write_text(json.dumps(dict(status='running',records=rows),indent=2)+'\n')
    (args.output/'manifest.json').write_text(json.dumps(dict(status='observed',records=rows,scope='Existing malformed-primary fixtures; read-only API results, not predefined rejection assertions'),indent=2)+'\n')


if __name__=='__main__':main()
