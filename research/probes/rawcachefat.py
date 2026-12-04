# SPDX-License-Identifier: GPL-3.0-only
"""Reopen a file after changing its FAT12 link through raw I/O."""
import hashlib,json,pathlib,subprocess,sys,tempfile
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def assembly():
    def query(n):return f'''mov dx,offset filename
mov ax,0x3d00
int 0x21
jc fail
mov word ptr [handle],ax
mov bx,ax
xor cx,cx
mov dx,512
mov ax,0x4200
int 0x21
jc fail
mov bx,word ptr [handle]
mov dx,offset record+{n}
mov cx,1
mov ah,0x3f
int 0x21
jc fail
cmp ax,1
jne fail
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jc fail
'''
    def raw(write,lba):return f'''mov ax,1
mov bx,offset buffer
mov cx,1
mov dx,{lba}
push 0x0203
popf
int {38 if write else 37}
pop dx
jc fail
'''
    s='.intel_syntax noprefix\n.code16\n.global _start\n_start:\ncld\n'+query(0)+raw(False,1)+'''and word ptr [buffer+3],0xf000
or word ptr [buffer+3],8
'''+raw(True,1)+raw(True,10)+query(1)+'mov ah,0x0d\nint 0x21\n'+query(2)
    return s+'''mov si,offset record
mov cx,3
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,8
emit_done:
lodsb
out 0xe9,al
loop emit_done
mov ax,0x4c00
int 0x21
fail:
mov si,offset failure
mov cx,8
jmp emit_done
filename: .asciz "B:CHAIN.DAT"
handle: .word 0
record: .space 3
buffer: .space 512
done: .ascii "FAT DONE"
failure: .ascii "FAT FAIL"
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('CHAIN.DAT',b'A'*512+b'B'*512,first_cluster=2);volume.add_file('DONOR.DAT',b'C'*512,first_cluster=8);before=bytes(volume.data)
    with tempfile.TemporaryDirectory(prefix='gpldos-cache-fat-') as tmp:
        tmp=pathlib.Path(tmp);(tmp/'p.s').write_text(assembly())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        for native in [False,True]:
            media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
            for name,data in [('RFAT.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRFAT.COM\r\n')]:disk.replace(name,data)
            if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
            a=tmp/'a.img';a.write_bytes(disk.data);b=tmp/'b.img';b.write_bytes(before)
            output=boot(a,b'A> ' if native else b'FAT DONE',[('rfat',b'FAT DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
            stop=output.index(b'FAT DONE');values=output[stop-3:stop];expected=bytearray(before)
            for start in [512,5120]:expected[start+3]=(expected[start+3]&0xf0)|8
            assert b.read_bytes()==expected and a.read_bytes()==disk.data and media.read_bytes()==original
            rows.append({'runtime':'GPLDOS' if native else 'PC DOS','second_cluster_bytes':values.decode('ascii'),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
    (candidate/'build/raw-cache-fat.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Classic raw FAT12 first-copy and mirror link remap 2->5 to2->8, reopen before/after/reset; disposable deliberately remapped chain, no allocation/repair claim'},indent=2)+'\n')
    assert rows[0]['second_cluster_bytes']==rows[1]['second_cluster_bytes']=='BCC',rows


if __name__=='__main__':main()
