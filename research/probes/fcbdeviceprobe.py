# SPDX-License-Identifier: GPL-3.0-only
"""Compare FCB device search/delete without shell parsing or output-file reuse."""
import argparse,hashlib,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--package',type=Path,default=ROOT/'build/candidates/command-erase-v2')
    parser.add_argument('--output',type=Path,default=ROOT/'build/pcdos-fcb-device-v1')
    parser.add_argument('--target',default='NUL');parser.add_argument('--readonly',action='store_true')
    parser.add_argument('--clear-context',action='store_true');args=parser.parse_args()
    out=args.output.resolve();out.mkdir(exist_ok=False)
    assembly='''.intel_syntax noprefix
.code16
.global _start
_start:
push cs
pop ds
push cs
pop es
cld
mov di,offset dta
mov cx,64
mov al,0xcc
rep stosb
mov dx,offset dta
mov ah,0x1a
int 0x21
mov dx,offset fcb
mov ah,0x11
int 0x21
mov [result],ax
push cs
pop es
mov si,offset dta
mov di,offset found
mov cx,64
rep movsb
mov dx,offset dta
mov ah,0x13
int 0x21
mov [result+66],ax
mov ax,0x5900
xor bx,bx
int 0x21
mov [result+68],ax
mov dx,0xe9
mov si,offset begin
call text
mov si,offset result
mov cx,70
emit:
lodsb
out dx,al
loop emit
mov si,offset endmark
call text
mov ax,0x4c00
int 0x21
text:
lodsb
test al,al
jz text_done
out dx,al
jmp text
text_done:
ret
begin: .asciz "FCBDEV"
endmark: .asciz "ENDDEV"
fcb: .byte 0
.ascii "NUL        "
.space 25
dta: .space 64
result: .word 0
found: .space 64
.word 0,0
'''
    base_name,_,extension=args.target.upper().partition('.')
    assert 0<len(base_name)<=8 and len(extension)<=3 and all(c.isalnum() for c in base_name+extension)
    assembly=assembly.replace('.ascii "NUL        "',f'.ascii "{base_name:8}{extension:3}"')
    if args.clear_context:
        assembly=assembly.replace('mov dx,offset dta\nmov ah,0x13','mov dx,offset other\nmov ax,0x4300\nint 0x21\nmov dx,offset dta\nmov ah,0x13')
        assembly+='other: .asciz "FDEV.COM"\n'
    (out/'probe.s').write_text(assembly)
    subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
    reports=[]
    for runtime,base in [('pcdos',ROOT/'images/pcdos2000/disk01.img'),('gpldos',args.package.resolve()/'gpldos-boot.img')]:
        original=base.read_bytes();disk=Fat12(original);disk.replace('FDEV.COM',(out/'probe.com').read_bytes())
        if args.readonly:
            from voldata import Volume
            disk.replace(args.target,b'readonly fixture')
            volume=Volume(disk.data);volume.data[volume.lookup(args.target)['offset']+11]=1;disk.data=volume.data
        disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nFDEV\r\n')
        if runtime=='pcdos':disk.replace('CONFIG.SYS',b'FILES=40\r\n')
        image=out/(runtime+'.img');image.write_bytes(disk.data);log=out/(runtime+'.debug')
        command=['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor','none','-no-reboot','-boot','a','-drive',f'file={image},format=raw,if=floppy,index=0','-debugcon',f'file:{log}']
        with (out/(runtime+'.stderr')).open('w') as error:
            process=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=error)
            try:
                deadline=time.monotonic()+15
                while process.poll() is None and time.monotonic()<deadline:
                    data=log.read_bytes() if log.exists() else b''
                    if b'ENDDEV' in data:break
                    time.sleep(.05)
            finally:
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:process.kill();process.wait()
        data=log.read_bytes();start=data.index(b'FCBDEV')+6;payload=data[start:start+70]
        assert data[start+70:start+76]==b'ENDDEV' and base.read_bytes()==original
        after=Fat12(image.read_bytes())
        try:after.read('FDEV.COM');exists=True
        except FileNotFoundError:exists=False
        reports.append(dict(runtime=runtime,base_sha256=hashlib.sha256(original).hexdigest(),qemu_command=command,
            find_ax=int.from_bytes(payload[:2],'little'),dta_hex=payload[2:66].hex(),
            delete_ax=int.from_bytes(payload[66:68],'little'),extended_error=int.from_bytes(payload[68:70],'little'),probe_file_survives=exists))
    report=dict(status='FCB search/delete API observations retained',target=args.target,readonly=args.readonly,clear_context=args.clear_context,cases=reports,
        probe_sha256=hashlib.sha256((out/'probe.com').read_bytes()).hexdigest(),decompilation_entries=['0006:5c23','0006:5499'],
        limitations=['One standard FCB and NUL device; other device/search/attribute cases remain open',
            'Only AL is interpreted for FCB API status; full AX retained as observation'])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(reports,indent=2))

if __name__=='__main__':main()
