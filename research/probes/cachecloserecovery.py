# SPDX-License-Identifier: GPL-3.0-only
"""Failed buffered close handle release, later successful write and parent return."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from cachewriteprotect import ASM
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume
from shelllookup import program


def assembly():
    setup='''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
'''
    recovery='''mov byte ptr [active],0
mov bx,word ptr [handle]
mov dx,offset scratch
mov cx,1
mov ah,0x3f
int 0x21
pushf
pop word ptr [record+20]
mov word ptr [record+18],ax
mov dx,offset filename
mov ax,0x3d02
int 0x21
jc fail
mov word ptr [handle],ax
mov bx,ax
mov dx,offset record+22
mov cx,1
mov ah,0x3f
int 0x21
jc fail
mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc fail
mov bx,word ptr [handle]
mov dx,offset recovered
mov cx,1
mov ah,0x40
int 0x21
jc fail
cmp ax,1
jne fail
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jc fail
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
'''
    s=ASM.replace('mov dx,offset filename\n',setup+'mov dx,offset filename\n',1)
    s=s.replace('mov si,offset record\n',recovery+'mov si,offset record\n',1).replace('mov cx,18\n','mov cx,24\n',1).replace('record: .space 18','record: .space 24')
    s=s.replace('stop:\njmp stop','stop:\nmov ax,0x4c00\nint 0x21')
    return s+'''
fault13:
pushf
cmp byte ptr cs:[active],0
je chain13
cmp dl,1
jne chain13
cmp ah,3
jne chain13
cmp ch,0
jne chain13
cmp dh,1
jne chain13
cmp cl,16
je reject
cmp cl,2
jne chain13
reject:
popf
mov ah,3
stc
retf 2
chain13:
popf
ljmp cs:[old13]
old13: .long 0
active: .byte 1
scratch: .byte 0
recovered: .byte 'Y'
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-close-recover-') as tmp:
        tmp=pathlib.Path(tmp);(tmp/'p.s').write_text(assembly())
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        for native in [False,True]:
            media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
            for name,data in [('CPROT.COM',(tmp/'p.com').read_bytes()),('END.COM',program('CLEANUP PARENT DONE')),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCPROT.COM\r\nEND.COM\r\n')]:disk.replace(name,data)
            if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
            a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('LOCK.DAT',b'O'*512,first_cluster=2);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
            actions=[('cprot',b'PROT DONE'),('end',b'CLEANUP PARENT DONE')] if native else ()
            output=boot(a,b'A> ' if native else b'CLEANUP PARENT DONE',actions,extra_image=b,extra_floppy_writable=True)
            stop=output.index(b'PROT DONE');words=struct.unpack('<12H',output[stop-24:stop]);after=b.read_bytes();assert Volume(after).read_file('LOCK.DAT')==b'Y'+b'O'*511
            masked=bytearray(after);masked[33*512:34*512]=before[33*512:34*512];entry=volume.lookup('LOCK.DAT')['offset'];masked[entry+22:entry+26]=before[entry+22:entry+26]
            assert masked==before and a.read_bytes()==disk.data and media.read_bytes()==original
            rows.append({'runtime':'GPLDOS' if native else 'PC DOS','words':list(words),'parent_returned':b'CLEANUP PARENT DONE' in output,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
            (candidate/'build/cache-close-recovery.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'layout':'original9 words; old-handle read AX/FLAGS; reopened first byte','scope':'Injected write-protection failure on data/root, disable fault, old-handle read, reopen/read/write/close, program termination and parent marker; exact final data/media checked'},indent=2)+'\n')


if __name__=='__main__':main()
