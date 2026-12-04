# SPDX-License-Identifier: GPL-3.0-only
"""Observe VOL grammar and root-label/serial output on controlled media."""
import argparse
import struct
from pathlib import Path
from commandmatrix import run


def prepare_volume(disk,label):
    data=disk.data
    reserved=struct.unpack_from('<H',data,14)[0]
    fat_sectors=struct.unpack_from('<H',data,22)[0]
    root=(reserved+data[16]*fat_sectors)*512
    entries=struct.unpack_from('<H',data,17)[0]
    for pos in range(root,root+entries*32,32):
        if data[pos] not in (0,0xe5) and data[pos+11]&8:data[pos]=0xe5
    if label:
        pos=next(i for i in range(root,root+entries*32,32) if data[i] in (0,0xe5))
        data[pos:pos+32]=bytes(32);data[pos:pos+11]=label;data[pos+11]=8
    data[38]=0x29
    struct.pack_into('<I',data,39,0x1234abcd)
    data[43:54]=b'BOOT LABEL '
    actual=[bytes(data[i:i+11]) for i in range(root,root+entries*32,32)
            if data[i] not in (0,0xe5) and data[i+11]&8]
    assert actual==([label] if label else [])


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true')
    p.add_argument('--stem',default='vol-v1')
    p.add_argument('--label',choices=['none','short','full','spaces','dot'],default='none')
    p.add_argument('--more',action='store_true')
    p.add_argument('--cwd',action='store_true')
    p.add_argument('--signature',type=lambda value:int(value,0),default=0x29)
    p.add_argument('--serial',type=lambda value:int(value,0),default=0x1234abcd)
    a=p.parse_args()
    forms=['',' A:',' a:',' A',' Z:',' C:',' A:\\',' IFDIR',' PRESENT.DAT',
           ' /?','/?',' /X',' /X /?',' /? extra',' A: extra',' "A:"',
           ' = A:',' A: /?',' A:.',' A:*.*',' A:\\IFDIR',' A: A:',
           ' :',' 1:',' Z: /?']
    if a.label!='none':forms=['',' A:',' a:']
    if a.more:
        forms=[' Z: extra',' 1: extra',' A extra',' a:\\ extra',' A: /X',
               ' a:/X',' ;A:',',A:','=A:',' A:;',' A:,',' A: =',
               ' A: /X /?',' A: A: extra',' /?x']
    labels={'none':None,'short':b'TEST       ','full':b'ABCDEFGHIJK','spaces':b'ALPHA BETA ','dot':b'A.B C.DE FG'}
    label=labels[a.label]
    def prepare(disk):
        prepare_volume(disk,label)
        assert 0<=a.signature<=255 and 0<=a.serial<=0xffffffff
        disk.data[38]=a.signature
        struct.pack_into('<I',disk.data,39,a.serial)
    prefix='CD IFDIR\r\n' if a.cwd else ''
    cases=[dict(name=f'vol-{a.label}-{i:02}',body=f'ERR7.COM\r\n{prefix}VOL{tail}\r\nCD') for i,tail in enumerate(forms)]
    run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        prepare=prepare,capture_stderr=True,target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')


if __name__=='__main__':main()
