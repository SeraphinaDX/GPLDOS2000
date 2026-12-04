# SPDX-License-Identifier: GPL-3.0-only
"""Correlate ancestor CWD outcomes with directory and current FAT time."""
import pathlib,sys,tempfile,subprocess,json,hashlib,argparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
from boot import ROOT,boot
from reference import Fat12

MEASURE='''pushad
push es
mov ah,0x2f
int 0x21
mov word ptr [stamp_old_dta],bx
mov word ptr [stamp_old_dta+2],es
mov dx,offset stamp_dta
mov ah,0x1a
int 0x21
mov dx,offset old
mov cx,0x10
mov ah,0x4e
int 0x21
jc fail
mov dx,word ptr [stamp_dta+22]
call debug_word
mov ah,0x2c
int 0x21
xor bx,bx
mov bl,ch
shl bx,11
xor ax,ax
mov al,cl
shl ax,5
or bx,ax
shr dh,1
xor ax,ax
mov al,dh
or bx,ax
mov dx,bx
call debug_word
push ds
lds dx,dword ptr [stamp_old_dta]
mov ah,0x1a
int 0x21
pop ds
pop es
popad
'''
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--restore-time',action='store_true');parser.add_argument('--reset-current',action='store_true');args=parser.parse_args()
    measurement=MEASURE
    if args.restore_time:measurement=measurement.replace('mov ah,0x2c\n', '''mov bx,word ptr [stamp_dta+22]
mov ax,bx
shr ax,11
mov ch,al
mov ax,bx
shr ax,5
and al,63
mov cl,al
and bl,31
shl bl,1
mov dh,bl
inc dh
mov dl,50
mov ah,0x2d
int 0x21
mov ah,0x2c
''',1)
    if args.reset_current:measurement=measurement.replace('mov ah,0x2c\n','mov ah,0x2c\nint 0x21\nmov ah,0x2d\nint 0x21\nmov ah,0x2c\n',1)
    source=(ROOT/'tests/programs/dirren.s').read_text();marker='    mov dx, offset old\n    mov di, offset renamed\n    call rename'
    assert source.count(marker)==1
    source=source.replace(marker,measurement+marker,1)+'\nstamp_dta: .space 43\nstamp_old_dta: .long 0\n'
    original=(ROOT/'images/pcdos2000/disk01.img').read_bytes();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-cwdstamp-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        probe=(tmp/'p.com').read_bytes()
        for arguments in (('A T',) if args.restore_time or args.reset_current else ('A L','A T')):
            for iteration in range(5):
                disk=Fat12(original);disk.replace('DIRREN.COM',probe);disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nDIRREN.COM '+arguments.encode()+b'\r\n');p=tmp/'boot.img';p.write_bytes(disk.data)
                output=boot(p,b'DRENVER PASS',floppy_writable=True);line=output.decode('ascii');row={'arguments':arguments,'iteration':iteration,'directory_time':int(line[:4],16),'current_time':int(line[4:8],16),'cwd':'root' if 'DRENCWD ROOT' in line else 'stale','console':line};rows.append(row);print(row,flush=True)
    (ROOT/('build/cwdstamp-restore.json' if args.restore_time else ('build/cwdstamp-reset-current.json' if args.reset_current else 'build/cwdstamp-observations.json'))).write_text(json.dumps({'cases':rows,'probe_sha256':hashlib.sha256(probe).hexdigest(),'source_sha256':hashlib.sha256(source.encode()).hexdigest(),'reference_sha256':hashlib.sha256(original).hexdigest()},indent=2)+'\n')
