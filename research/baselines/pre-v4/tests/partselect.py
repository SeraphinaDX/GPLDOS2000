# SPDX-License-Identifier: GPL-3.0-only
"""Which primary partition becomes C:, and are further primaries exposed?"""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from partitions import blank
from voldata import Volume

CASES=((False,False,False),(False,True,False),(True,False,False),(True,True,False),
       (False,False,True),(False,True,True))


def program(drives=2):
    s=output_program();start=s.index('mov dx,offset text\nmov ah,9\nstc');end=s.index('mov bx,word ptr [saved]',start)
    calls=''
    for i,drive in enumerate(''.join(chr(67+i) for i in range(drives))):
        calls+=f'''mov dx,offset name{i}
mov ax,0x3d00
int 0x21
jc error{i}
mov word ptr [input_handle],ax
mov bx,ax
mov dx,offset results+{i*6+4}
mov cx,1
mov ah,0x3f
int 0x21
error{i}:
mov word ptr [results+{i*6}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{i*6+2}],ax
mov bx,word ptr [input_handle]
mov ah,0x3e
int 0x21
mov word ptr [input_handle],0xffff
'''
    length=drives*6+1
    calls+=f'mov dl,0\nmov ah,0x0e\nint 0x21\nmov byte ptr [results+{drives*6}],al\n'
    s=s[:start]+calls+s[end:]
    s=s.replace('mov cx,24\nmov ah,0x40',f'mov cx,{length}\nmov ah,0x40')
    initial=','.join(str(v) for v in ([0,0,0,0,0xcc,0]*drives+[0]))
    names='\n'.join(f'name{i}: .asciz "{drive}:\\\\ID.DAT"' for i,drive in enumerate(''.join(chr(67+i) for i in range(drives))))
    return s.replace('results: .space 24',f'results: .byte {initial}\ninput_handle: .word 0xffff\n'+names)


def disk_image(case,volumes=2):
    first,second,reverse=case
    starts=(63,50400,100800,151200)[:volumes];count=49152
    data=bytearray(((starts[-1]+count+1007)//1008)*1008*512)
    def chs(lba):
        cylinder,remainder=divmod(lba,1008);head,sector=divmod(remainder,63)
        return bytes((head,sector+1|((cylinder>>2)&0xc0),cylinder&255))
    for i,start in enumerate(starts):
        volume=Volume(blank((ROOT/'build/boot.bin').read_bytes(),24));volume.add_file('ID.DAT',bytes((65+i,)))
        struct.pack_into('<I',volume.data,28,start)
        data[start*512:(start+count)*512]=volume.data
        slot=1-i if reverse else i;offset=446+slot*16
        active=(i==2) if volumes==4 else (first,second)[i]
        data[offset:offset+16]=bytes((0x80 if active else 0,))+chs(start)+bytes((6,))+chs(start+count-1)+struct.pack('<II',start,count)
    data[510:512]=b'\x55\xaa'
    return data


def run(native,case,tmp,probe,volumes=2):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes()
    floppy=Fat12(original);floppy.replace('PSELECT.COM',probe);floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPSELECT\r\n')
    image=tmp/'boot.img';image.write_bytes(floppy.data)
    hard=tmp/'c.img';disk=disk_image(case,volumes);hard.write_bytes(disk)
    boot(image,b'A> ' if native else b'COUT PASS',[('pselect',b'COUT PASS')] if native else (),hard_disk=hard,hard_disk_readonly=False,floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('STATUS.BIN')
    assert hard.read_bytes()==disk and source.read_bytes()==original
    return result

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-partselect-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(program())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        probe=(tmp/'p.com').read_bytes()
        records=[]
        for case in CASES:
            reference=run(False,case,tmp,probe);native=run(True,case,tmp,probe)
            assert native==reference,(case,native.hex(),reference.hex())
            assert reference[12]==native[12]==5
            records.append(dict(case=case,reference=reference.hex(),native=native.hex(),
                                lastdrive_return_difference=False))
        (tmp/'p.s').write_text(program(4))
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        probe=(tmp/'p.com').read_bytes();case=(False,False,False)
        reference=run(False,case,tmp,probe,4);native=run(True,case,tmp,probe,4)
        assert native==reference and native[24]==6,(native.hex(),reference.hex())
        assert bytes(native[i*6+4] for i in range(4))==b'CABD'
        records.append(dict(four_primaries=True,reference=reference.hex(),native=native.hex()))
    (ROOT/'build/partselect-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'Primary selection: {len(CASES)} C:/D: cases plus all four primaries passed; LASTDRIVE capacity matches')
