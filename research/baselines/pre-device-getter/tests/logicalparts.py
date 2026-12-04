# SPDX-License-Identifier: GPL-3.0-only
"""Logical-volume ordering and EBR-relative addresses against PC DOS."""
import pathlib
import tempfile
import subprocess
import struct
import hashlib
import json
from boot import ROOT,boot
from reference import Fat12
from partselect import program as select_program
from partitions import blank
from voldata import Volume


def program(drives=2):
    s=select_program(drives)
    setup='''mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov dx,offset critical_fail
mov ax,0x2524
int 0x21
'''
    s=s.replace('mov dx,offset name0',setup+'mov dx,offset name0',1)
    restore='push ds\nlds dx,dword ptr [old24]\nmov ax,0x2524\nint 0x21\npop ds\n'
    s=s.replace('mov bx,word ptr [saved]',restore+'mov bx,word ptr [saved]',1)
    return s+'\nold24: .long 0\ncritical_fail:\nmov al,3\niret\n'


def disk_image(primary=True,active_second=False,extended_type=5):
    ext=100800 if primary else 1008
    ebrs=(ext,ext+50400);count=49152;end=((ebrs[-1]+63+count+1007)//1008)*1008
    data=bytearray(((end+1007)//1008)*1008*512)
    def chs(lba):
        cylinder,remainder=divmod(lba,1008);head,sector=divmod(remainder,63)
        return bytes((head,sector+1|((cylinder>>2)&0xc0),cylinder&255))
    def entry(kind,start,length,relative=None,active=False):
        return bytes((0x80 if active else 0,))+chs(start)+bytes((kind,))+chs(start+length-1)+struct.pack('<II',start if relative is None else relative,length)
    def volume(start,identity,hidden=None):
        v=Volume(blank((ROOT/'build/boot.bin').read_bytes(),24));v.data[3:11]=b'GPL  3.3';v.add_file('ID.DAT',identity)
        struct.pack_into('<I',v.data,28,start if hidden is None else hidden);data[start*512:(start+count)*512]=v.data
    if primary:
        for i,start in enumerate((63,50400)):
            volume(start,bytes((65+i,)))
            data[446+i*16:462+i*16]=entry(6,start,(50400-start) if i==0 else (100800-start),active=(i==1 if active_second else i==0))
    slot=2 if primary else 0
    data[446+slot*16:462+slot*16]=entry(extended_type,ext,end-ext)
    data[510:512]=b'\x55\xaa'
    for i,ebr in enumerate(ebrs):
        volume(ebr+63,bytes((76+i,)),63)
        data[ebr*512+446:ebr*512+462]=entry(6,ebr+63,(ebrs[i+1] if i+1<len(ebrs) else end)-ebr-63,63)
        if i==0:
            data[ebr*512+462:ebr*512+478]=entry(extended_type,ebrs[1],end-ebrs[1],ebrs[1]-ext)
        data[ebr*512+510:ebr*512+512]=b'\x55\xaa'
    return data


def run(native,case,tmp,probe,data=None):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes()
    floppy=Fat12(original);floppy.replace('LSELECT.COM',probe);floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nLSELECT\r\n')
    image=tmp/'boot.img';image.write_bytes(floppy.data)
    hard=tmp/'c.img';data=disk_image(*case) if data is None else data;hard.write_bytes(data)
    boot(image,b'A> ' if native else b'COUT PASS',[('lselect',b'COUT PASS')] if native else (),
         hard_disk=hard,hard_disk_readonly=False,floppy_writable=True)
    result=Volume(image.read_bytes()).read_file('STATUS.BIN')
    assert hard.read_bytes()==data and source.read_bytes()==original
    return result

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-logical-') as t:
        tmp=pathlib.Path(t)
        cases=(((True,False,5),b'ALMB'),((True,True,5),b'BLMA'),
               ((False,False,5),b'LM'),((True,False,0x0f),b'AB'))
        for case,identities in cases:
            n=len(identities)
            (tmp/'p.s').write_text(program(n))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            reference=run(False,case,tmp,(tmp/'p.com').read_bytes())
            native=run(True,case,tmp,(tmp/'p.com').read_bytes())
            assert native==reference,(case,native.hex(),reference.hex())
            assert bytes(native[i*6+4] for i in range(n))==identities
            assert all(native[i*6:i*6+4]==b'\x01\x00\x00\x00' for i in range(n))
            assert native[-1]==reference[-1]==max(5,n+2)
            records.append(dict(case=case,reference=reference.hex(),native=native.hex(),identities=identities.decode()))
    (ROOT/'build/logicalparts-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'Logical volumes: {len(cases)} PC DOS ordering/read comparisons passed; LASTDRIVE capacity matches')
