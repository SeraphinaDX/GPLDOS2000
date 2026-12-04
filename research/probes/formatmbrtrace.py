# SPDX-License-Identifier: GPL-3.0-only
"""Trace native FORMAT's BIOS MBR writes on one disposable boundary fixture."""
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


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(exist_ok=False)
    source=(ROOT/'build/fat4085-format-native-reference/launcher.s').read_text()
    source=source.replace('mov dx,offset utility\n','''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov ax,0x3521
int 0x21
mov word ptr [old21],bx
mov word ptr [old21+2],es
mov dx,offset trace13
mov ax,0x2513
int 0x21
mov dx,offset trace21
mov ax,0x2521
int 0x21
push cs
pop es
mov dx,offset utility
''',1)
    source=source.replace('mov si,offset marker\n','''push ds
lds dx,dword ptr [old21]
mov ax,0x2521
int 0x21
pop ds
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
mov dx,offset trace_name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset trace_count
mov cx,2180
mov ah,0x40
int 0x21
jc fail
cmp ax,2180
jne fail
mov ah,0x3e
int 0x21
jc fail
mov si,offset marker
''',1)
    source+='''
trace21:
mov word ptr cs:[last_ax],ax
mov word ptr cs:[last_cx],cx
push bp
mov bp,sp
pushf
push ax
push bx
mov ax,word ptr ss:[bp+2]
mov word ptr cs:[last_ip],ax
mov ax,word ptr ss:[bp+4]
mov word ptr cs:[last_cs],ax
cmp word ptr cs:[last_ax],0x440d
jne trace21_chain
cmp cx,0x0841
jne trace21_chain
mov bx,dx
mov ax,word ptr [bx+1]
mov word ptr cs:[last_packet],ax
mov ax,word ptr [bx+3]
mov word ptr cs:[last_packet+2],ax
mov ax,word ptr [bx+5]
mov word ptr cs:[last_packet+4],ax
mov ax,word ptr [bx+7]
mov word ptr cs:[last_packet+6],ax
trace21_chain:
pop bx
pop ax
popf
pop bp
jmp far ptr cs:[old21]
trace13:
push bp
mov bp,sp
pushf
pusha
push ds
push es
cmp dl,0x80
jne trace_chain
cmp ah,3
jne trace_chain
cmp cx,1
jne trace_chain
cmp dh,0
jne trace_chain
mov si,word ptr cs:[trace_count]
cmp si,16
jb trace_store
inc word ptr cs:[trace_dropped]
jmp trace_chain
trace_store:
imul si,si,40
mov word ptr cs:[trace_rows+si],ax
mov word ptr cs:[trace_rows+si+2],bx
mov word ptr cs:[trace_rows+si+4],cx
mov word ptr cs:[trace_rows+si+6],dx
mov ax,es
mov word ptr cs:[trace_rows+si+8],ax
mov ax,ds
mov word ptr cs:[trace_rows+si+10],ax
mov ax,word ptr ss:[bp+2]
mov word ptr cs:[trace_rows+si+12],ax
mov ax,word ptr ss:[bp+4]
mov word ptr cs:[trace_rows+si+14],ax
mov ax,word ptr cs:[last_ax]
mov word ptr cs:[trace_rows+si+16],ax
mov ax,word ptr cs:[last_cx]
mov word ptr cs:[trace_rows+si+18],ax
mov al,byte ptr es:[bx+450]
mov byte ptr cs:[trace_rows+si+20],al
mov al,byte ptr es:[bx+466]
mov byte ptr cs:[trace_rows+si+21],al
mov al,byte ptr es:[bx+482]
mov byte ptr cs:[trace_rows+si+22],al
mov al,byte ptr es:[bx+498]
mov byte ptr cs:[trace_rows+si+23],al
mov ax,word ptr es:[bx+510]
mov word ptr cs:[trace_rows+si+24],ax
mov ax,word ptr ss:[bp+10]
mov word ptr cs:[trace_rows+si+26],ax
mov ax,word ptr cs:[last_ip]
mov word ptr cs:[trace_rows+si+28],ax
mov ax,word ptr cs:[last_cs]
mov word ptr cs:[trace_rows+si+30],ax
mov ax,word ptr cs:[last_packet]
mov word ptr cs:[trace_rows+si+32],ax
mov ax,word ptr cs:[last_packet+2]
mov word ptr cs:[trace_rows+si+34],ax
mov ax,word ptr cs:[last_packet+4]
mov word ptr cs:[trace_rows+si+36],ax
mov ax,word ptr cs:[last_packet+6]
mov word ptr cs:[trace_rows+si+38],ax
mov di,word ptr cs:[trace_count]
imul di,di,96
add di,offset caller_bytes
mov si,word ptr ss:[bp+2]
sub si,32
mov ax,word ptr ss:[bp+4]
mov ds,ax
push cs
pop es
mov cx,96
cld
rep movsb
inc word ptr cs:[trace_count]
trace_chain:
pop es
pop ds
popa
popf
pop bp
jmp far ptr cs:[old13]
old13: .long 0
old21: .long 0
last_ax: .word 0
last_cx: .word 0
last_ip: .word 0
last_cs: .word 0
last_packet: .space 8
trace_name: .asciz "TRMBR.BIN"
trace_count: .word 0
trace_dropped: .word 0
trace_rows: .space 640
caller_bytes: .space 1536
'''
    (args.output/'launcher.s').write_text(source)
    before=(ROOT/'build/fixed-fat-boundary-v1-corrected-fixtures/4085-fat16-input.img').read_bytes()
    media=ROOT/'images/pcdos2000/disk01.img';original=media.read_bytes()
    utility=ROOT/'DOS/FORMAT.COM';binary=utility.read_bytes()
    with tempfile.TemporaryDirectory(prefix='gpldos-format-mbr-trace-') as temp:
        w=Path(temp);(w/'run.s').write_text(source)
        subprocess.run(['as','--32','-o',str(w/'run.o'),str(w/'run.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'run.com'),str(w/'run.o')],check=True)
        probe=(w/'run.com').read_bytes();(args.output/'launcher.com').write_bytes(probe)
        disk=Fat12(original)
        for name,data in [('FORMAT.COM',binary),('RUNFMT.COM',probe),('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRUNFMT.COM\r\n')]:disk.replace(name,data)
        image=w/'a.img';image.write_bytes(disk.data);hard=w/'c.img';hard.write_bytes(before)
        try:
            console=boot(image,b'NATIVE FORMAT DONE',floppy_writable=True,hard_disk=hard,
                         hard_disk_readonly=False,hard_disk_geometry=(100,16,63),startup_timeout=60)
            v=Volume(image.read_bytes());raw=v.read_file('TRMBR.BIN');result=v.read_file('FRES.BIN')
            screen=v.read_file('FDSTAT.TXT')
            (args.output/'screen.txt').write_text('\n'.join(screen[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n')
            (args.output/'trace.bin').write_bytes(raw);(args.output/'result.bin').write_bytes(result)
            (args.output/'console.bin').write_bytes(console)
            count,dropped=struct.unpack_from('<2H',raw);assert count<=16 and len(raw)==2180
            rows=[]
            for i in range(count):
                r=raw[4+i*40:4+(i+1)*40];vals=struct.unpack_from('<10H',r)
                code=raw[644+i*96:644+(i+1)*96];(args.output/('caller-%02d.bin'%i)).write_bytes(code)
                rows.append(dict(ax=vals[0],bx=vals[1],cx=vals[2],dx=vals[3],es=vals[4],ds=vals[5],
                    caller_ip=vals[6],caller_cs=vals[7],last_dos_ax=vals[8],last_dos_cx=vals[9],
                    partition_types=list(r[20:24]),signature=int.from_bytes(r[24:26],'little'),
                    near_return_ip=int.from_bytes(r[26:28],'little'),
                    dos_caller_ip=int.from_bytes(r[28:30],'little'),
                    dos_caller_cs=int.from_bytes(r[30:32],'little'),
                    dos_track_packet=list(struct.unpack_from('<4H',r,32))))
            report=dict(status='observed',rows=rows,dropped=dropped,exit_words=struct.unpack('<3H',result),
                utility_sha256=hashlib.sha256(binary).hexdigest(),source_media_sha256=hashlib.sha256(original).hexdigest(),
                input_sha256=hashlib.sha256(before).hexdigest(),scope='Native FORMAT4085 boundary; transparent INT13 CHS MBR-write hook plus last INT21 context; EDD writes not captured')
        except Exception as error:
            report=dict(status='failed',error=repr(error));raise
        finally:
            after=hard.read_bytes();(args.output/'disk-after.img').write_bytes(after)
            report['output_sha256']=hashlib.sha256(after).hexdigest();report['changed_sectors']=[i for i in range(len(before)//512) if before[i*512:(i+1)*512]!=after[i*512:(i+1)*512]]
            (args.output/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        assert media.read_bytes()==original and utility.read_bytes()==binary
    print(json.dumps(report))


if __name__=='__main__':main()
