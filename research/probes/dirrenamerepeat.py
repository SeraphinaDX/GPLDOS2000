# SPDX-License-Identifier: GPL-3.0-only
"""Repeat ancestor-rename/CWD observations on disposable PC DOS disks."""
import pathlib,sys,tempfile,subprocess,json,hashlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
from boot import boot,ROOT
from reference import Fat12

if __name__=='__main__':
    rows=[];source=(pathlib.Path(__file__).with_name('dirren-baseline.s')).read_text()
    assert hashlib.sha256(source.encode()).hexdigest()=='c74bd7125ed2ed38f1087687021b6bd54d526963581432e0d342522cc4f68304'
    original=(ROOT/'images/pcdos2000/disk01.img').read_bytes()
    source=source.replace('exit:\n','''exit:
    mov si,offset completed_marker
completed_emit:
    lodsb
    test al,al
    jz completed_exit
    out 0xe9,al
    jmp completed_emit
completed_exit:
''',1)+'\ncompleted_marker: .asciz "ORACLE DONE"\n'
    real_popen=subprocess.Popen
    with tempfile.TemporaryDirectory(prefix='gpldos-dirrename-repeat-') as t:
        tmp=pathlib.Path(t)
        for fixed,delay in ((False,False),(True,False),(True,True)):
            s=source
            if delay:
                marker="moves:\n    mov byte ptr [stage], 'C'"
                s=s.replace(marker,'''moves:
    pushad
    xor ah,ah
    int 0x1a
    mov bx,dx
rename_delay:
    xor ah,ah
    int 0x1a
    sub dx,bx
    cmp dx,40
    jb rename_delay
    popad
    mov byte ptr [stage], 'C' ''',1)
            (tmp/'p.s').write_text(s);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            probe=(tmp/'p.com').read_bytes()
            def popen(args,*a,**kw):
                if args[0]=='qemu-system-i386' and fixed:args=[*args,'-rtc','base=2026-01-01T12:00:00,clock=vm']
                return real_popen(args,*a,**kw)
            subprocess.Popen=popen
            try:
                for iteration in range(6):
                    disk=Fat12(original);disk.replace('DIRREN.COM',probe);disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nDIRREN.COM A\r\n')
                    image=tmp/'boot.img';image.write_bytes(disk.data)
                    output=boot(image,b'ORACLE DONE',floppy_writable=True)
                    row={'fixed_rtc':fixed,'delay_ticks':40 if delay else 0,'iteration':iteration,'passed':b'DRENVER PASS' in output,'console':output.decode('ascii'),'probe_sha256':hashlib.sha256(probe).hexdigest()};rows.append(row);print(row,flush=True)
            finally:subprocess.Popen=real_popen
    assert (ROOT/'images/pcdos2000/disk01.img').read_bytes()==original
    (ROOT/'build/dirrename-repeat.json').write_text(json.dumps({'cases':rows,'reference_sha256':hashlib.sha256(original).hexdigest()},indent=2)+'\n')
