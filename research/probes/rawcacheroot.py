# SPDX-License-Identifier: GPL-3.0-only
"""Cached root lookup must observe a raw attribute change."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def assembly(packet,attribute):
    s='.intel_syntax noprefix\n.code16\n.global _start\n_start:\ncld\n'
    def query(offset):return f'''mov dx,offset filename
mov ax,0x4300
int 0x21
jc fail
mov word ptr [record+{offset}],cx
'''
    def raw(write):return f'''mov word ptr [packet+8],cs
mov ax,1
mov bx,{'offset packet' if packet else 'offset buffer'}
mov cx,{65535 if packet else 1}
mov dx,19
push 0x0203
popf
int {38 if write else 37}
pop dx
jc fail
'''
    s+=query(0)+raw(False)+f'or byte ptr [buffer+{attribute}],2\n'+raw(True)+query(2)+'mov ah,0x0d\nint 0x21\n'+query(4)
    return s+'''mov si,offset record
mov cx,6
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,9
emit_done:
lodsb
out 0xe9,al
loop emit_done
mov ax,0x4c00
int 0x21
fail:
mov si,offset failure
mov cx,9
jmp emit_done
filename: .asciz "B:ROOT.DAT"
record: .space 6
packet: .word 19,0,1,buffer,0
buffer: .space 512
done: .ascii "ROOT DONE"
failure: .ascii "ROOT FAIL"
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('ROOT.DAT',b'O'*512,first_cluster=2)
    before=bytes(volume.data);entry=volume.lookup('ROOT.DAT')['offset'];assert entry//512==19;attribute=entry%512+11
    with tempfile.TemporaryDirectory(prefix='gpldos-cache-root-') as tmp:
        tmp=pathlib.Path(tmp)
        for packet in [False,True]:
            (tmp/'p.s').write_text(assembly(packet,attribute))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('RROOT.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRROOT.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                a=tmp/'a.img';a.write_bytes(disk.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'ROOT DONE',[('rroot',b'ROOT DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
                stop=output.index(b'ROOT DONE');words=struct.unpack('<3H',output[stop-6:stop]);expected=(before[entry+11],before[entry+11]|2,before[entry+11]|2);assert words==expected,words
                after=bytearray(before);after[entry+11]|=2;assert b.read_bytes()==after and a.read_bytes()==disk.data and media.read_bytes()==original
                rows.append({'runtime':'GPLDOS' if native else 'PC DOS','packet':packet,'attribute_queries':list(words),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
    (candidate/'build/raw-cache-root.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Clean FAT12 root cache, raw hidden-attribute change, AH4300 before/after/reset; exact one-byte disk mutation'},indent=2)+'\n')


if __name__=='__main__':main()
