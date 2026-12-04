# SPDX-License-Identifier: GPL-3.0-only
"""Capture raw A: CDS around ancestor rename and the following get-CWD call."""
import pathlib,sys,tempfile,subprocess,json,hashlib,re,argparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
from boot import ROOT,boot
from reference import Fat12

DUMP='''
dump_cds:
    pushad
    push es
    push ax
    mov al,'['
    out 0xe9,al
    pop ax
    out 0xe9,al
    mov ah,0x52
    int 0x21
    les di,dword ptr es:[bx+0x16]
    mov cx,88
dump_cds_byte:
    movzx dx,byte ptr es:[di]
    inc di
    push cx
    call debug_word
    pop cx
    loop dump_cds_byte
    mov al,']'
    out 0xe9,al
    pop es
    popad
    ret
'''
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--flush-before',action='store_true');parser.add_argument('--relative-first',action='store_true');parser.add_argument('--delay-after',action='store_true');args=parser.parse_args()
    source=(ROOT/'tests/programs/dirren.s').read_text()
    marker='    mov dx, offset old\n    mov di, offset renamed\n    call rename'
    assert source.count(marker)==1
    if args.flush_before:source=source.replace(marker,'    mov ah,0x0d\n    int 0x21\n'+marker,1)
    source=source.replace(marker,"    mov al,'B'\n    call dump_cds\n"+marker,1)
    source=source.replace("    mov byte ptr [stage], 'J'", "    mov al,'A'\n    call dump_cds\n    mov byte ptr [stage], 'J'",1)
    extra=''
    if args.delay_after:extra+='pushad\nxor ah,ah\nint 0x1a\nmov bx,dx\nafter_rename_wait:\nxor ah,ah\nint 0x1a\nsub dx,bx\ncmp dx,40\njb after_rename_wait\npopad\n'
    if args.relative_first:
        extra+="""mov dx,offset relative_name
mov ax,0x3d00
int 0x21
pushf
pop word ptr [relative_flags]
mov word ptr [relative_handle],ax
mov dx,ax
call debug_word
mov dx,word ptr [relative_flags]
and dx,1
call debug_word
test word ptr [relative_flags],1
jnz relative_finished
mov bx,word ptr [relative_handle]
call read_payload
mov ah,0x3e
int 0x21
jc fail
relative_finished:
mov al,'R'
call dump_cds
"""
    source=source.replace("    mov byte ptr [stage], 'J'",extra+"    mov byte ptr [stage], 'J'",1)
    source+='\nrelative_name: .asciz "KEEP.DAT"\nrelative_flags: .word 0\nrelative_handle: .word 0\n'
    source=source.replace('    call root_reset\n',"    call root_reset\n    mov al,'C'\n    call dump_cds\n",1)+DUMP
    original=(ROOT/'images/pcdos2000/disk01.img').read_bytes();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-cwdsnapshot-') as t:
        tmp=pathlib.Path(t);(tmp/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        probe=(tmp/'p.com').read_bytes()
        for arguments in ('A L','A T'):
            for iteration in range(3):
                disk=Fat12(original);disk.replace('DIRREN.COM',probe);disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nDIRREN.COM '+arguments.encode()+b'\r\n');image=tmp/'boot.img';image.write_bytes(disk.data)
                output=boot(image,b'DRENVER PASS',floppy_writable=True);text=output.decode('ascii');snapshots={}
                for label,raw in re.findall(r'\[([BACR])([0-9A-F]{352})\]',text):
                    data=bytes(int(raw[i:i+4],16) for i in range(0,len(raw),4));snapshots[label]={'raw':data.hex(),'path':data[:67].split(b'\0')[0].decode('ascii'),'flags':int.from_bytes(data[67:69],'little'),'cluster_word_49':int.from_bytes(data[73:75],'little')}
                assert set(snapshots)==({'B','A','C','R'} if args.relative_first else {'B','A','C'}),text
                row={'arguments':arguments,'iteration':iteration,'snapshots':snapshots,'outcome':'root' if 'DRENCWD ROOT' in text else 'stale','console':text};rows.append(row);print(arguments,iteration,row['outcome'],{k:(v['path'],v['cluster_word_49']) for k,v in snapshots.items()},flush=True)
    assert (ROOT/'images/pcdos2000/disk01.img').read_bytes()==original
    (ROOT/('build/cwdsnapshot'+('-flushbefore' if args.flush_before else '')+('-relative' if args.relative_first else '')+('-delayafter' if args.delay_after else '')+'-observations.json')).write_text(json.dumps({'cases':rows,'probe_sha256':hashlib.sha256(probe).hexdigest(),'reference_sha256':hashlib.sha256(original).hexdigest(),'source_sha256':hashlib.sha256(source.encode()).hexdigest()},indent=2)+'\n')
