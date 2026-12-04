# SPDX-License-Identifier: GPL-3.0-only
"""Controlled BIOS Ctrl-Break notifications versus keyboard Ctrl-C bytes."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from breakpoll import program as polling_program,FUNCTIONS
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(enabled,mode):
    source=polling_program(enabled)
    old='mov cx,0x2e03\nmov ah,5\nint 0x16\nmov cx,0x2d58\nmov ah,5\nint 0x16\n'
    event=''
    if mode in ('flag','both'):
        event+='push es\nmov ax,0x40\nmov es,ax\nor byte ptr es:[0x71],0x80\npop es\n'
    if mode in ('notify','both','double'):
        event+='int 0x1b\n'*(2 if mode=='double' else 1)
    event+='mov cx,0x2d58\nmov ah,5\nint 0x16\n'
    assert old in source
    return source.replace(old,event)


def run(native,enabled,mode,tmp):
    (tmp/'p.s').write_text(program(enabled,mode))
    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original=source.read_bytes();disk=Fat12(original)
    disk.replace('HBRK.COM',(tmp/'p.com').read_bytes());disk.replace('DATA.DAT',b'data')
    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nHBRK\r\n')
    image=tmp/'disk.img';image.write_bytes(disk.data)
    boot(image,b'A> ' if native else b'COUT PASS',[('hbrk',b'COUT PASS')] if native else (),floppy_writable=True)
    volume=Volume(image.read_bytes());result=volume.read_file('STATUS.BIN')
    rows=[(hex(fn),result[i*4],result[i*4+1],int.from_bytes(result[i*4+2:i*4+4],'little')) for i,fn in enumerate(FUNCTIONS)]
    no_poll={2,9,0x33,0x50,0x51,0x59,0x62,0xff}
    for fn,row in zip(FUNCTIONS,rows):
        trap=0
        if mode!='flag' and (fn in (8,0x0b) or (enabled and fn>=0x0d and fn not in no_poll)):
            trap=1
        pending=0 if fn==8 or (mode=='flag' and fn in (6,7)) else 88
        assert row[1:3]==(trap,pending),(mode,enabled,fn,row)
        if fn in (6,7,8):
            expected=3 if mode!='flag' and fn in (6,7) else 88
            assert row[3]&255==expected,(mode,fn,row)
    echo=volume.read_file('OUTPUT.DAT')
    assert echo.count(b'^C')==sum(row[1] for row in rows)
    assert volume.read_file('DATA.DAT')==b'data'
    assert volume.mirrors_equal()
    assert source.read_bytes()==original
    return {'runtime':'GPLDOS' if native else 'PC DOS','break_enabled':enabled,'event':mode,
            'rows':rows,'echo_hex':echo.hex(),
            'source_sha256':hashlib.sha256(original).hexdigest(),
            'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()}

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-hwbreak-') as t:
        records=[]
        for mode in ('notify','flag','both','double'):
            for enabled in (False,True):
                reference=run(False,enabled,mode,pathlib.Path(t))
                native=run(True,enabled,mode,pathlib.Path(t))
                assert [r[:3] for r in native['rows']]==[r[:3] for r in reference['rows']],(mode,enabled)
                assert native['echo_hex']==reference['echo_hex'],(mode,enabled)
                records.extend((reference,native))
    (ROOT/'build/hwbreak-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: BIOS break notification/flag distinction, coalescing, BREAK polling, raw/checked input and flush; PC DOS oracle')
