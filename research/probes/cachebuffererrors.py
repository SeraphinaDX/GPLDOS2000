# SPDX-License-Identifier: GPL-3.0-only
"""Compare buffered close attempts for injected BIOS error statuses."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from cachewriteprotect import ASM
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def assembly(status):
    setup='''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
'''
    s=ASM.replace('mov dx,offset filename\n',setup+'mov dx,offset filename\n',1).replace('mov cx,18\n','mov cx,22\n',1).replace('record: .space 18','record: .space 22')
    return s+f'''
fault13:
pushf
cmp dl,1
jne chain13
cmp ah,3
jne chain13
cmp ch,0
jne chain13
cmp dh,1
jne chain13
cmp cl,16
je data_fault
cmp cl,2
jne chain13
inc word ptr cs:[record+20]
jmp reject
data_fault:
inc word ptr cs:[record+18]
reject:
popf
mov ah,{status}
stc
retf 2
chain13:
popf
ljmp cs:[old13]
old13: .long 0
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-buffer-errors-') as tmp:
        tmp=pathlib.Path(tmp)
        for status in [4,0x10,0x20,0x80]:
            (tmp/'p.s').write_text(assembly(status))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('CPROT.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCPROT.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('LOCK.DAT',b'O'*512,first_cluster=2);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'PROT DONE',[('cprot',b'PROT DONE')] if native else (),extra_image=b,extra_floppy_writable=True,command_prompt_suffix=None)
                stop=output.index(b'PROT DONE');words=struct.unpack('<11H',output[stop-22:stop]);assert b.read_bytes()==before and a.read_bytes()==disk.data and media.read_bytes()==original
                assert words[0]==1 and not words[1]&1 and words[2]==0 and words[5]==ord('X') and words[7]&1,words
                rows.append({'runtime':'GPLDOS' if native else 'PC DOS','injected_status':status,'words':list(words),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
                (candidate/'build/cache-buffer-errors.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'layout':'write AX,FLAGS,callback count; read AX,FLAGS,byte; close AX,FLAGS,callback count; data/root BIOS fault counts','scope':'Buffered existing FAT12 file close with INT24 Fail; stop after close, no exit cleanup claim'},indent=2)+'\n')


if __name__=='__main__':main()
