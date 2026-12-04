# SPDX-License-Identifier: GPL-3.0-only
"""Independent writes and persistence across active-first primary volumes."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from boot import ROOT,boot
from reference import Fat12
from partselect import disk_image
from writes import check
from voldata import Volume


def run(native,tmp,dprobe,cwdprobe,layout=None):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes()
    if layout is None:
        disk=disk_image((False,True,False));starts=(63,50400);c_index,d_index=1,0;identities=(b'A',b'B')
    else:
        disk,starts,c_index,d_index,identities=layout
    hard=tmp/'c.img';hard.write_bytes(disk)
    floppy=Fat12(original);floppy.replace('WRTTEST.COM',(ROOT/'build/wrttest.com').read_bytes());floppy.replace('DWRITE.COM',dprobe);floppy.replace('MCWD.COM',cwdprobe)
    image=tmp/'boot.img'
    def execute(commands,marker=b'WRTTEST PASS'):
        floppy.replace('AUTOEXEC.BAT',('@ECHO OFF\r\n'+('' if native else '\r\n'.join(commands)+'\r\n')).encode())
        image.write_bytes(floppy.data)
        boot(image,b'A> ' if native else marker,[(command,marker) for command in commands] if native else (),
             hard_disk=hard,hard_disk_readonly=False,floppy_writable=True)
        if not native and len(commands)>1:
            # Each oracle phase is a single command; use separate boots for verification.
            raise AssertionError('reference command phases must contain one command')
    size=49152*512
    ranges=[(start*512,start*512+size) for start in starts]
    def volume(data,index): return data[ranges[index][0]:ranges[index][1]]
    execute(['wrttest'])
    after_c=hard.read_bytes();assert volume(after_c,d_index)==volume(disk,d_index)
    check(volume(after_c,c_index),False)
    execute(['dwrite'])
    after_d=hard.read_bytes();assert volume(after_d,c_index)==volume(after_c,c_index)
    check(volume(after_d,d_index),False)
    for index in (0,1):
        v=Volume(volume(after_d,index));assert v.read_file('ID.DAT')==identities[index]
        if native: assert v.read_file('WRITE.DAT')[3001:5000]==bytes(1999)
    execute(['mcwd'],b'MCWD PASS')
    after_d=hard.read_bytes()
    assert all(Volume(volume(after_d,i)).mirrors_equal() for i in (0,1))
    for command in ('wrttest v','dwrite v'):
        execute([command]);assert hard.read_bytes()==after_d
    assert after_d[:ranges[0][0]]==disk[:ranges[0][0]]
    assert after_d[ranges[0][1]:ranges[1][0]]==disk[ranges[0][1]:ranges[1][0]]
    assert after_d[ranges[1][1]:]==disk[ranges[1][1]:]
    assert source.read_bytes()==original
    return dict(runtime='GPLDOS' if native else 'PC DOS',
                volume_sha256=[hashlib.sha256(volume(after_d,i)).hexdigest() for i in (0,1)])

def probes(tmp):
    s=(ROOT/'tests/programs/wrttest.s').read_text().replace('"C:', '"D:')
    (tmp/'d.s').write_text(s)
    subprocess.run(['as','--32','-o',str(tmp/'d.o'),str(tmp/'d.s')],cwd=ROOT,check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'d.com'),str(tmp/'d.o')],check=True)
    subprocess.run(['as','--32','-o',str(tmp/'cwd.o'),str(ROOT/'tests/programs/partcwd.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'cwd.com'),str(tmp/'cwd.o')],check=True)
    return (tmp/'d.com').read_bytes(),(tmp/'cwd.com').read_bytes()

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-partmulti-') as t:
        tmp=pathlib.Path(t);dprobe,cwdprobe=probes(tmp)
        records=[run(native,tmp,dprobe,cwdprobe) for native in (False,True)]
    (ROOT/'build/partmulti-results.json').write_text(json.dumps(dict(cases=records,
        kernel_sha256=hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest()),indent=2)+'\n')
    print('Primary volumes: C:/D: isolated writes, independent cwd, active ordering and reboot persistence passed in both runtimes')
