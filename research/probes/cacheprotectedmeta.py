# SPDX-License-Identifier: GPL-3.0-only
"""Observe protected metadata operation/close results with an INT24 Fail handler."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume
CASES=['timestamp','truncate','create','mkdir','delete','rename']


def assembly(case):
    s='''.intel_syntax noprefix
.code16
.global _start
_start:
cld
mov dx,offset critical
mov ax,0x2524
int 0x21
'''
    if case in ['timestamp','truncate']:
        s+='''mov dx,offset filename
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
mov bx,ax
'''
    operations={'timestamp':'mov cx,0x645c\nmov dx,0x5822\nmov ax,0x5701\nint 0x21\n','truncate':'xor cx,cx\nmov ah,0x40\nint 0x21\n','create':'mov dx,offset fresh\nxor cx,cx\nmov ah,0x3c\nint 0x21\n','mkdir':'mov dx,offset folder\nmov ah,0x39\nint 0x21\n','delete':'mov dx,offset filename\nmov ah,0x41\nint 0x21\n','rename':'push cs\npop es\nmov dx,offset filename\nmov di,offset fresh\nmov ah,0x56\nint 0x21\n'}
    s+=operations[case]+'''pushf
pop word ptr [record+2]
mov word ptr [record],ax
mov ax,word ptr [calls]
mov word ptr [record+4],ax
'''
    if case=='create':s+='''test word ptr [record+2],1
jnz report
mov ax,word ptr [record]
mov word ptr [handle],ax
'''
    if case in ['timestamp','truncate','create']:
        s+='''mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
pushf
pop word ptr [record+8]
mov word ptr [record+6],ax
'''
    return s+'''report:
mov ax,word ptr [calls]
mov word ptr [record+10],ax
mov si,offset record
mov cx,12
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
stop:
jmp stop
failed:
mov si,offset failure
mov cx,9
jmp emit_done
critical:
inc word ptr cs:[calls]
mov al,3
iret
calls: .word 0
handle: .word 0
record: .space 12
filename: .asciz "B:LOCK.DAT"
fresh: .asciz "B:NEW.DAT"
folder: .asciz "B:NEWDIR"
done: .ascii "META DONE"
failure: .ascii "META FAIL"
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    trace='--trace' in sys.argv
    retry_once='--retry-once' in sys.argv
    drive_a='--drive=a' in sys.argv
    cases=[arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--case=')] or CASES
    assert all(case in CASES for case in cases)
    with tempfile.TemporaryDirectory(prefix='gpldos-protected-meta-') as tmp:
        tmp=pathlib.Path(tmp)
        for case in cases:
            asm=assembly(case)
            if drive_a:
                asm=asm.replace('B:', 'A:')
            if retry_once:
                asm=asm.replace('inc word ptr cs:[calls]\nmov al,3', 'inc word ptr cs:[calls]\ncmp word ptr cs:[calls],1\njne critical_fail\nmov al,1\niret\ncritical_fail:\nmov al,3',1)
            if trace:
                from abstrace import instrument
                asm=instrument(asm,drive=0 if drive_a else 1,result_label='record')
                asm=asm.replace('critical:\n','''critical:
mov word ptr cs:[critical_regs],ax
mov word ptr cs:[critical_regs+2],di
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
mov cx,4
critical_body:
lodsb
out 0xe9,al
loop critical_body
pop ds
popa
''',1)
                asm+='\ncritical_marker: .ascii "CRIT!"\ncritical_regs: .space 4\n'
            (tmp/'p.s').write_text(asm)
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('PMETA.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                if drive_a:disk.replace('LOCK.DAT',b'O'*512)
                a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('LOCK.DAT',b'O'*512,first_cluster=2);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'META DONE',[('pmeta',b'META DONE')] if native else (),extra_image=b,command_prompt_suffix=None)
                stop=output.index(b'META DONE');words=struct.unpack('<6H',output[stop-12:stop]);assert b.read_bytes()==before and a.read_bytes()==disk.data and media.read_bytes()==original
                rows.append({'runtime':'GPLDOS' if native else 'PC DOS','case':case,'words':list(words),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
                if trace:
                    from abstrace import decode
                    rows[-1]['bios_events']=decode(output)
                    calls=[];cursor=0
                    while (cursor:=output.find(b'CRIT!',cursor))>=0:
                        calls.append(list(struct.unpack('<2H',output[cursor+5:cursor+9])));cursor+=9
                    rows[-1]['critical_AX_DI']=calls
                destination=candidate/('build/cache-protected-meta'+('-trace' if trace else '')+('-retry' if retry_once else '')+('-drive-a' if drive_a else '')+'.json')
                destination.write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'layout':'operation AX/FLAGS/callback count; close AX/FLAGS/total callback count (close fields zero when inapplicable)','scope':f'Readonly FAT12 {"A" if drive_a else "B"}:, INT24 Fail, fresh boot per operation; stop after operation/close, not process cleanup'},indent=2)+'\n')


if __name__=='__main__':main()
