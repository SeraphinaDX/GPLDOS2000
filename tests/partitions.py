# SPDX-License-Identifier: GPL-3.0-only
"""Primary-partition I/O, persistence and writes confined to the volume."""
import pathlib
import tempfile
import struct
import hashlib
import json
import sys
from boot import ROOT,boot
from reference import Fat12
from writes import check
sys.path.insert(0,str(ROOT/'tools'))
from mkvol import blank


def disk_image(volume,start,kind,slot):
    count=len(volume)//512
    disk=bytearray(b'\xa5'*(start*512))
    disk.extend(volume)
    disk.extend(b'\x5a'*(((start+count+1007)//1008*1008-start-count)*512))
    disk[446:510]=bytes(64)
    def chs(lba):
        cylinder,remainder=divmod(lba,1008);head,sector=divmod(remainder,63)
        return bytes((head,sector+1|((cylinder>>2)&0xc0),cylinder&255))
    offset=446+slot*16
    disk[offset:offset+16]=bytes((0x80,))+chs(start)+bytes((kind,))+chs(start+count-1)+struct.pack('<II',start,count)
    if slot:
        disk[446:462]=bytes((0,))+chs(1)+bytes((0x83,))+chs(start-1)+struct.pack('<II',1,start-1)
    disk[510:512]=b'\x55\xaa'
    struct.pack_into('<I',disk,start*512+28,start)
    return disk


def run(native,start,size,kind,slot,tmp):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();floppy=Fat12(original)
    floppy.replace('WRTTEST.COM',(ROOT/'build/wrttest.com').read_bytes())
    floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\n' if native else b'@ECHO OFF\r\nWRTTEST\r\n')
    image=tmp/'boot.img';image.write_bytes(floppy.data)
    volume=blank((ROOT/'build/boot.bin').read_bytes(),size)
    if size is None:
        volume[3:11]=b'GPL  3.3'
        volume[21]=0xf8
        volume[36]=0x80
        struct.pack_into('<HH',volume,24,63,16)
        volume[512]=volume[5120]=0xf8
    hard=tmp/'c.img';before=disk_image(volume,start,kind,slot);hard.write_bytes(before)
    boot(image,b'A> ' if native else b'WRTTEST PASS', [('wrttest',b'WRTTEST PASS')] if native else (),
         hard_disk=hard,hard_disk_readonly=False,floppy_writable=True)
    after=hard.read_bytes();begin=start*512;end=begin+len(volume)
    assert after[:begin]==before[:begin] and after[end:]==before[end:]
    digest=check(after[begin:end],native)
    if not native:
        floppy=Fat12(image.read_bytes());floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nWRTTEST v\r\n');image.write_bytes(floppy.data)
    boot(image,b'A> ' if native else b'WRTTEST PASS', [('wrttest v',b'WRTTEST PASS')] if native else (),
         hard_disk=hard,hard_disk_readonly=False,floppy_writable=True)
    assert hard.read_bytes()==after
    assert source.read_bytes()==original
    return dict(runtime='GPLDOS' if native else 'PC DOS',start=start,size_mib=size,
                partition_type=kind,slot=slot,content_sha256=digest,
                volume_sha256=hashlib.sha256(after[begin:end]).hexdigest())

if __name__=='__main__':
    records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-partitions-') as t:
        for start,size,kind,slot in ((63,24,6,0),(2048,24,6,2),(65536,24,6,0),(63,None,1,0),(63,24,4,0)):
            for native in (False,True):
                records.append(run(native,start,size,kind,slot,pathlib.Path(t)))
                print('PASS',records[-1]['runtime'],start,size,kind,slot,flush=True)
    (ROOT/'build/partition-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
