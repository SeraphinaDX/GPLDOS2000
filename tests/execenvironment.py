# SPDX-License-Identifier: GPL-3.0-only
"""Compare explicit EXEC environment copying/ownership/trailers with PC DOS."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
from boot import ROOT,boot
from reference import Fat12

def compile_com(work,name,source):
    (work/(name+'.s')).write_text(source)
    subprocess.run(['as','--32',str(work/(name+'.s')),'-o',str(work/(name+'.o'))],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/(name+'.com')),str(work/(name+'.o'))],check=True)
    return (work/(name+'.com')).read_bytes()

def main():
    p=argparse.ArgumentParser();p.add_argument('--candidate',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False);records=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-exec-environment-') as temp:
        work=Path(temp)
        for size in [512,513,1024,4096,32768,32769]:
            work=a.output/str(size);work.mkdir()
            valid=size<=32768
            child=f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,word ptr [0x2c]
mov es,ax
xor di,di
mov cx,0x8000
xor al,al
repne scasb
jne fail
scasb
jne fail
cmp di,{size}
jne fail
cmp word ptr es:[di],1
jne fail
add di,2
mov si,offset path
compare_path:
lodsb
cmp al,byte ptr es:[di]
jne fail
inc di
test al,al
jnz compare_path
mov ax,es
dec ax
mov es,ax
mov ax,cs
cmp word ptr es:[1],ax
jne fail
cmp word ptr es:[3],{(size+15+15)//16}
jb fail
mov ax,0x4c00
int 0x21
fail:
mov ax,0x4c01
int 0x21
path:.asciz "A:\\\\CHECK.COM"
'''
            parent=f'''.intel_syntax noprefix
.code16
.global _start
_start:
mov bx,0x1000
mov ah,0x4a
int 0x21
jc fail
mov ax,cs
add ax,offset environment/16
mov word ptr [params],ax
mov es,ax
xor di,di
mov cx,{size}
mov al,'A'
rep stosb
mov word ptr es:[0],0x3d58
mov word ptr es:[{size-2}],0
mov ax,cs
mov word ptr [params+4],ax
mov word ptr [params+8],ax
mov word ptr [params+12],ax
push cs
pop es
mov dx,offset filename
mov bx,offset params
mov ax,0x4b00
int 0x21
'''
            parent+=('jc fail\nmov ah,0x4d\nint 0x21\ntest ax,ax\njnz fail\n' if valid else 'jnc fail\ncmp ax,10\njne fail\n')
            parent+='''mov si,offset passed
jmp emit
fail:
mov si,offset failed
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
filename:.asciz "A:\\\\CHECK.COM"
params:.word 0,tail,0,0x5c,0,0x6c,0
tail:.byte 0,13
passed:.asciz "EXEC ENVIRONMENT PASS\\r\\n"
failed:.asciz "EXEC ENVIRONMENT FAIL\\r\\n"
.balign 16
environment:.space 32770
'''
            # Link-time paragraph value; assembler division of relocations is invalid.
            parent=parent.replace('add ax,offset environment/16','mov dx,offset environment\nshr dx,4\nadd ax,dx')
            child=child.replace('jne fail', 'jne child_failed')
            child=child.replace('child_failed','fail')
            diagnostics=[]
            for i in range(child.count('jne fail')):
                child=child.replace('jne fail\n',f'jne child_diagnostic_{i}\n',1);diagnostics.append(f'child_diagnostic_{i}:\nmov al,{65+i}\nout 0xe9,al\njmp fail')
            child+='\n'+'\n'.join(diagnostics)+'\n'
            run=compile_com(work,'run',parent);check=compile_com(work,'check',child)
            for runtime,source in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPL-DOS',a.candidate)]:
                before=source.read_bytes();disk=Fat12(before);disk.replace('RUN.COM',run);disk.replace('CHECK.COM',check)
                if runtime=='PC DOS':disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nRUN.COM\r\n')
                image=work/'a.img';image.write_bytes(disk.data)
                log=boot(image,b'EXEC ENVIRONMENT PASS\r\n' if runtime=='PC DOS' else b'GPL-DOS 2000 command interpreter\r\nA> ',[] if runtime=='PC DOS' else [('run',b'EXEC ENVIRONMENT PASS\r\nA> ')],floppy_writable=True)
                assert b'EXEC ENVIRONMENT FAIL' not in log and source.read_bytes()==before
                records.append(dict(runtime=runtime,strings_bytes=size,accepted=valid,invalid_error=None if valid else 10,console=log.decode(errors='replace')));print('PASS',runtime,size,flush=True)
    (a.output/'validation.json').write_text(json.dumps(dict(status='passed',candidate_sha256=hashlib.sha256(a.candidate.read_bytes()).hexdigest(),cases=records,checks=['exact string extent','full executed pathname trailer','child MCB ownership and sufficient allocation','32768-byte scan boundary and invalid-environment error10']),indent=2)+'\n')
if __name__=='__main__':main()
