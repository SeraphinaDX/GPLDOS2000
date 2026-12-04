# SPDX-License-Identifier: GPL-3.0-only
"""Dirty cache behavior on a failed two-sector raw transfer."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


from rawcachemulti import assembly as base_assembly


def instrument(text,write,partial):
    setup="""mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
"""
    text=text.replace('mov ax,1\nmov bx,',setup+'mov ax,1\nmov bx,',1)
    restore="""pop dx
pushf
pop word ptr [raw_flags]
mov word ptr [raw_ax],ax
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
"""
    text=text.replace('pop dx\njc fail\n',restore,1)
    text=text.replace('mov si,offset record\n','mov si,offset raw_ax\nmov cx,6\nraw_emit:\nlodsb\nout 0xe9,al\nloop raw_emit\nmov si,offset record\n',1)
    transfer="""pusha
mov al,1
pushf
lcall cs:[old13]
popa
""" if partial else ''
    text+=f"""
fault13:
pushf
cmp dl,1
jne chain13
cmp ch,0
jne chain13
cmp dh,1
jne chain13
cmp ah,{3 if write else 2}
jne chain13
cmp cl,17
je reject13
cmp cl,16
jne chain13
cmp al,2
jb chain13
{transfer}reject13:
inc word ptr cs:[fault_count]
popf
mov ah,4
stc
retf 2
chain13:
popf
ljmp cs:[old13]
old13: .long 0
raw_ax: .word 0
raw_flags: .word 0
fault_count: .word 0
"""
    return text


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-cache-multi-') as tmp:
        tmp=pathlib.Path(tmp)
        for write in [False,True]:
            for partial in [False,True]:
                (tmp/'p.s').write_text(instrument(base_assembly(write,False),write,partial))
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
                    stop=output.index(b'MULTI DONE');values=output[stop-5:stop];errors=struct.unpack('<3H',output[stop-11:stop-5]);assert errors[0]==0x0408 and errors[1]&1 and errors[2]==5,errors
                    after=b.read_bytes();final=Volume(after);masked=bytearray(after)
                    for n in range(3):
                        expected=(b'N'*512 if partial and n==0 else b'O'*512) if write and n<2 else bytes([65+n])+b'O'*511
                        assert final.read_file(f'FILE{n}.DAT')==expected
                        entry=volume.lookup(f'FILE{n}.DAT')['offset'];masked[entry+22:entry+26]=before[entry+22:entry+26]
                    masked[33*512:36*512]=before[33*512:36*512]
                    assert masked==before and a.read_bytes()==disk.data and media.read_bytes()==original
                    rows.append({'runtime':'GPLDOS' if native else 'PC DOS','write':write,'partial':partial,'raw_error_words':list(errors),'values_hex':values.hex(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()})
                    print(rows[-1],flush=True)
    (candidate/'build/raw-cache-partial.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Classic failed two-sector read/write with optional physical first-sector transfer; three dirty files, third outside interval; exact file/media checks'},indent=2)+'\n')


if __name__=='__main__':main()
