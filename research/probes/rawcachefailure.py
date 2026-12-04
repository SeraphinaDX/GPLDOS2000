# SPDX-License-Identifier: GPL-3.0-only
"""Dirty-cache behavior after a BIOS-rejected raw sector operation."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT,source
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def instrument(assembly,write):
    setup='''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
'''
    assembly=assembly.replace('mov ax,1\nmov bx,offset sector_buffer',setup+'mov ax,1\nmov bx,offset sector_buffer',1)
    restore='''push ax
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
pop ax
'''
    assembly=assembly.replace('mov word ptr [record+2],ax\n',restore+'mov word ptr [record+2],ax\n',1)
    assembly+=f'''
fault13:
pushf
cmp dl,1
jne chain13
cmp ch,0
jne chain13
cmp dh,1
jne chain13
cmp cl,16
jne chain13
cmp ah,{3 if write else 2}
jne chain13
inc word ptr cs:[fault_count]
popf
mov ah,4
stc
retf 2
chain13:
popf
ljmp cs:[old13]
old13: .long 0
fault_count: .word 0
'''
    assembly=assembly.replace('mov si,offset record\n','mov ax,word ptr [fault_count]\nmov word ptr [record],ax\nmov si,offset record\n',1)
    return assembly


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-cache-failure-') as tmp:
        tmp=pathlib.Path(tmp)
        for dirty in [False,True]:
            for write in [False,True]:
                asm=instrument(source(dirty,write,'none'),write);(tmp/'p.s').write_text(asm)
                subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
                subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
                for native in [False,True]:
                    media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                    for name,data in [('COHER.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCOHER.COM\r\n')]:disk.replace(name,data)
                    if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                    a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('COHER.DAT',b'O'*512,first_cluster=2)
                    before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                    output=boot(a,b'A> ' if native else b'COHER DONE',[('coher',b'COHER DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
                    stop=output.index(b'COHER DONE');words=struct.unpack('<17H',output[stop-34:stop]);assert words[0]==5 and words[1]==0x0408 and words[2]&1,(native,dirty,write,words)
                    for i in [5,8,10,13,15]:assert words[i]&1==0,(i,words)
                    after=b.read_bytes();final=Volume(after).read_file('COHER.DAT');assert words[16]==final[0]
                    masked=bytearray(after);masked[33*512:34*512]=before[33*512:34*512];entry=volume.lookup('COHER.DAT')['offset'];masked[entry+22:entry+26]=before[entry+22:entry+26]
                    assert masked==before and media.read_bytes()==original and a.read_bytes()==disk.data
                    rows.append({'runtime':'GPLDOS' if native else 'PC DOS','dirty':dirty,'raw_write':write,'words':list(words),'final_first_byte':final[0],'file_sha256':hashlib.sha256(final).hexdigest(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
                    (candidate/'build/raw-cache-failure.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'One FAT12 data sector, BIOS04 persistent failure, hook restored before ordinary file reads/close'},indent=2)+'\n')


if __name__=='__main__':main()
