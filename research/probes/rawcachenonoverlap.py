# SPDX-License-Identifier: GPL-3.0-only
"""A raw write to the adjacent free sector must retain dirty file data."""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile
from absolutecoherence import ROOT, source
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve()
    rows=[]
    assembly=source(True,True,'none').replace('mov dx,33\n','mov dx,34\n')
    with tempfile.TemporaryDirectory(prefix='gpldos-nonoverlap-') as tmp:
        tmp=pathlib.Path(tmp)
        (tmp/'p.s').write_text(assembly)
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        for native in [False,True]:
            media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
            original=media.read_bytes();disk=Fat12(original)
            for name,data in [('COHER.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCOHER.COM\r\n')]:disk.replace(name,data)
            if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
            a=tmp/'a.img';a.write_bytes(disk.data)
            volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('COHER.DAT',b'O'*512,first_cluster=2)
            before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
            output=boot(a,b'A> ' if native else b'COHER DONE',[('coher',b'COHER DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
            stop=output.index(b'COHER DONE');words=struct.unpack('<17H',output[stop-34:stop]);after=b.read_bytes();final=Volume(after)
            for i in [2,5,8,10,13,15]:assert words[i]&1==0,(i,words)
            assert words[6]==words[11]==ord('X') and words[16]==ord('N'),words
            assert final.read_file('COHER.DAT')==b'X'+b'O'*511
            assert after[34*512:35*512]==b'N'*512
            masked=bytearray(after);masked[33*512:35*512]=before[33*512:35*512]
            entry=volume.lookup('COHER.DAT')['offset'];masked[entry+22:entry+26]=before[entry+22:entry+26]
            assert masked==before and media.read_bytes()==original and a.read_bytes()==disk.data
            rows.append({'runtime':'GPLDOS' if native else 'PC DOS','words':list(words),'file_sha256':hashlib.sha256(final.read_file('COHER.DAT')).hexdigest(),'media_sha256':hashlib.sha256(original).hexdigest()})
    (candidate/'build/raw-cache-nonoverlap.json').write_text(json.dumps({'rows':rows,'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'scope':'One dirty data sector survives adjacent-sector raw write on FAT12 B:; exact media changes checked'},indent=2)+'\n')
    print('PASS: adjacent raw write retains dirty file sector on both runtimes')


if __name__=='__main__':main()
