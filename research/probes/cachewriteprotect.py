# SPDX-License-Identifier: GPL-3.0-only
"""Observe buffered write/close errors on a BIOS-protected B: floppy."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume

ASM='''.intel_syntax noprefix
.code16
.global _start
_start:
cld
mov dx,offset handler
mov ax,0x2524
int 0x21
mov dx,offset filename
mov ax,0x3d02
int 0x21
jc fail
mov word ptr [handle],ax
mov bx,ax
mov dx,offset changed
mov cx,1
mov ah,0x40
int 0x21
pushf
pop word ptr [record+2]
mov word ptr [record],ax
mov ax,word ptr [calls]
mov word ptr [record+4],ax
mov bx,word ptr [handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc fail
mov bx,word ptr [handle]
mov dx,offset record+10
mov cx,1
mov ah,0x3f
int 0x21
pushf
pop word ptr [record+8]
mov word ptr [record+6],ax
mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
pushf
pop word ptr [record+14]
mov word ptr [record+12],ax
mov ax,word ptr [calls]
mov word ptr [record+16],ax
mov si,offset record
mov cx,18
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
# Stop before process exit: retained dirty buffers may trigger more failures.
stop:
jmp stop
fail:
mov si,offset failure
mov cx,9
jmp emit_done
handler:
inc word ptr cs:[calls]
mov al,3
iret
calls: .word 0
handle: .word 0
filename: .asciz "B:LOCK.DAT"
changed: .byte 'X'
record: .space 18
done: .ascii "PROT DONE"
failure: .ascii "PROT FAIL"
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    trace='--trace' in sys.argv
    asm=ASM
    if trace:
        from abstrace import instrument
        asm=instrument(asm,drive=1,result_label='record')
        asm=asm.replace('handler:\n','''handler:
mov word ptr cs:[critical_regs],ax
mov word ptr cs:[critical_regs+2],di
mov word ptr cs:[critical_regs+4],bp
mov word ptr cs:[critical_regs+6],si
pusha
push ds
push cs
pop ds
mov si,offset critical_marker
mov cx,5
critical_prefix:
lodsb
out 0xe9,al
loop critical_prefix
mov si,offset critical_regs
mov cx,8
critical_body:
lodsb
out 0xe9,al
loop critical_body
pop ds
popa
''',1)
        asm+='\ncritical_marker: .ascii "CRIT!"\ncritical_regs: .space 8\n'
    with tempfile.TemporaryDirectory(prefix='gpldos-cache-protect-') as tmp:
        tmp=pathlib.Path(tmp);(tmp/'p.s').write_text(asm)
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        for native in [False,True]:
            media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
            for name,data in [('CPROT.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCPROT.COM\r\n')]:disk.replace(name,data)
            if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
            a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('LOCK.DAT',b'O'*512,first_cluster=2);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
            output=boot(a,b'A> ' if native else b'PROT DONE',[('cprot',b'PROT DONE')] if native else (),extra_image=b,command_prompt_suffix=None)
            stop=output.index(b'PROT DONE');words=struct.unpack('<9H',output[stop-18:stop]);assert b.read_bytes()==before and a.read_bytes()==disk.data and media.read_bytes()==original
            rows.append({'runtime':'GPLDOS' if native else 'PC DOS','words':list(words),'source_sha256':hashlib.sha256(original).hexdigest(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
            if trace:
                from abstrace import decode
                rows[-1]['bios_events']=decode(output)
                critical=[];cursor=0
                while (cursor:=output.find(b'CRIT!',cursor))>=0:
                    critical.append(list(struct.unpack('<4H',output[cursor+5:cursor+13])));cursor+=13
                rows[-1]['critical_AX_DI_BP_SI']=critical
    destination=candidate/('build/cache-writeprotect-trace.json' if trace else 'build/cache-writeprotect.json')
    destination.write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'layout':'write AX,FLAGS,INT24 count; read AX,FLAGS,byte; close AX,FLAGS,INT24 count','scope':'One-byte existing-file buffered write on readonly FAT12 B:, INT24 Fail; observation stops after close, no exit cleanup claim'},indent=2)+'\n')


if __name__=='__main__':main()
