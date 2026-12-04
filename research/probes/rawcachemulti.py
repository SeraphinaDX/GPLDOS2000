# SPDX-License-Identifier: GPL-3.0-only
"""Two-sector raw access with three dirty files, including a nonoverlap."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def assembly(write,packet):
    s='.intel_syntax noprefix\n.code16\n.global _start\n_start:\ncld\n'
    for n in range(3):
        s+=f'''mov dx,offset name{n}
mov ax,0x3d02
int 0x21
jc fail
mov word ptr [handles+{n*2}],ax
mov bx,ax
mov dx,offset changed{n}
mov cx,1
mov ah,0x40
int 0x21
jc fail
'''
    s+='''push cs
pop es
mov di,offset buffer
mov cx,1024
mov al,'N'
rep stosb
mov word ptr [packet+8],cs
mov ax,1
mov bx,'''+('offset packet' if packet else 'offset buffer')+f'''
mov cx,{65535 if packet else 2}
mov dx,33
push 0x0203
popf
int {38 if write else 37}
pop dx
jc fail
mov al,byte ptr [buffer]
mov byte ptr [record],al
mov al,byte ptr [buffer+512]
mov byte ptr [record+1],al
'''
    for n in range(3):
        s+=f'''mov bx,word ptr [handles+{n*2}]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc fail
mov bx,word ptr [handles+{n*2}]
mov dx,offset record+{n+2}
mov cx,1
mov ah,0x3f
int 0x21
jc fail
mov bx,word ptr [handles+{n*2}]
mov ah,0x3e
int 0x21
jc fail
'''
    s+='''mov si,offset record
mov cx,5
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,10
emit_done:
lodsb
out 0xe9,al
loop emit_done
mov ax,0x4c00
int 0x21
fail:
mov si,offset failure
mov cx,10
jmp emit_done
handles: .space 6
record: .space 5
packet: .word 33,0,2,buffer,0
buffer: .space 1024
done: .ascii "MULTI DONE"
failure: .ascii "MULTI FAIL"
'''
    for n in range(3):s+=f'name{n}: .asciz "B:FILE{n}.DAT"\nchanged{n}: .byte {65+n}\n'
    return s


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-cache-multi-') as tmp:
        tmp=pathlib.Path(tmp)
        for write in [False,True]:
            for packet in [False,True]:
                (tmp/'p.s').write_text(assembly(write,packet))
                subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
                subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
                for native in [False,True]:
                    media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                    for name,data in [('MULTI.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nMULTI.COM\r\n')]:disk.replace(name,data)
                    if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                    a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()))
                    for n in range(3):volume.add_file(f'FILE{n}.DAT',b'O'*512,first_cluster=2+n)
                    before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                    output=boot(a,b'A> ' if native else b'MULTI DONE',[('multi',b'MULTI DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
                    stop=output.index(b'MULTI DONE');values=output[stop-5:stop];assert values==(b'NNNNC' if write else b'ABABC'),values
                    after=b.read_bytes();final=Volume(after);masked=bytearray(after)
                    for n in range(3):
                        expected=b'N'*512 if write and n<2 else bytes([65+n])+b'O'*511
                        assert final.read_file(f'FILE{n}.DAT')==expected
                        entry=volume.lookup(f'FILE{n}.DAT')['offset'];masked[entry+22:entry+26]=before[entry+22:entry+26]
                    masked[33*512:36*512]=before[33*512:36*512]
                    assert masked==before and a.read_bytes()==disk.data and media.read_bytes()==original
                    rows.append({'runtime':'GPLDOS' if native else 'PC DOS','write':write,'packet':packet,'values_hex':values.hex(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()})
                    print(rows[-1],flush=True)
    (candidate/'build/raw-cache-multi.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Classic/packet two-sector read/write, three dirty FAT12 files; third dirty sector outside raw interval survives; exact final file bytes and media-change mask'},indent=2)+'\n')


if __name__=='__main__':main()
