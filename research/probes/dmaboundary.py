# SPDX-License-Identifier: GPL-3.0-only
"""Read into non-aligned segment aliases; reject BIOS DMA page crossings."""
import pathlib,sys,tempfile,subprocess,json,hashlib,argparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
import driverload
import blockcritical


def program(low,enforce=True):
    setup=f'''
xor eax,eax
mov ax,cs
shl eax,4
add eax,0xffff
and eax,0xffff0000
shr eax,4
add ax,0x801
mov word ptr [dma_segment],ax
mov es,ax
mov di,{(low-0x8010)&65535}
mov word ptr [dma_offset],di
dec di
mov cx,1026
mov al,0xcc
rep stosb
'''
    body=blockcritical.ASM
    body=body.replace('mov dx,offset faultname',setup+'mov dx,offset faultname',1)
    body=body.replace('mov dx,offset faultbuffer\nmov cx,1024', '''mov dx,word ptr [dma_offset]
push ds
mov ax,word ptr [dma_segment]
mov ds,ax
mov cx,1024''',1)
    body=body.replace('mov word ptr [results],ax','pop ds\nmov word ptr [results],ax',1)
    start=body.index('push cs\npop es\nmov si,offset faultbuffer')
    end=body.index('push ds\nlds dx,dword ptr [old13]',start)
    body=body[:start]+'''push ds
mov si,word ptr [dma_offset]
mov ax,word ptr [dma_segment]
mov ds,ax
push cs
pop es
mov di,offset results+24
mov cx,16
rep movsb
add si,496
mov di,offset results+40
mov cx,16
rep movsb
mov si,word ptr cs:[dma_offset]
mov cx,1024
xor dx,dx
check_bytes:
lodsb
cmp al,'Q'
je byte_ok
inc dx
byte_ok:
loop check_bytes
mov word ptr cs:[results+64],dx
mov si,word ptr cs:[dma_offset]
mov al,byte ptr [si-1]
mov byte ptr cs:[results+66],al
mov al,byte ptr [si+1024]
mov byte ptr cs:[results+67],al
pop ds
'''+body[end:]
    tail=blockcritical.TAIL
    start=tail.index('fault13:');end=tail.index('fault24:',start)
    tail=tail[:start]+'''fault13:
cmp ah,2
jne chain13
pushad
inc word ptr cs:[results+68]
movzx ecx,al
shl ecx,9
xor eax,eax
mov ax,es
shl eax,4
movzx edx,bx
add eax,edx
and eax,0xffff
add eax,ecx
cmp eax,0x10000
ja bad_dma
popad
jmp chain13
bad_dma:
inc word ptr cs:[results+70]
popad
push bp
mov bp,sp
or word ptr ss:[bp+6],1
pop bp
mov ah,9
iret
chain13:
ljmp cs:[old13]
'''+tail[end:]
    if not enforce:tail=tail.replace('bad_dma:\ninc word ptr cs:[results+70]', 'bad_dma:\ninc word ptr cs:[results+72]\npopad\njmp chain13\nunused_rejection:\ninc word ptr cs:[results+70]',1)
    else:tail=tail.replace('bad_dma:\n','bad_dma:\ninc word ptr cs:[results+72]\n',1)
    tail+='\ndma_segment: .word 0\ndma_offset: .word 0\n'
    s=driverload.output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
    return (s[:a]+body+s[b:]).replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40').replace('results: .space 24','results: .space 208')+tail


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--observe-only',action='store_true');parser.add_argument('--kernel',type=pathlib.Path,required=True);parser.add_argument('--tag',default='dma');args=parser.parse_args();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-dma-') as t:
        tmp=pathlib.Path(t);driver,_=driverload.build(tmp)
        for low in (0x1000,0xfd00,0xfe00,0xff00,0xff80):
            (tmp/'p.s').write_text(program(low,not args.observe_only));subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            captures={}
            for native in (False,True):
                extra=[('FAULT.DAT',b'Q'*4096)]+([('KERNEL.SYS',args.kernel.read_bytes())] if native else [])
                r,_=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS\r\n',tmp,driver,(tmp/'p.com').read_bytes(),extra)
                key='native' if native else 'reference';captures[key]={'api_ax':driverload.word(r,0),'api_cf':driverload.word(r,2),'critical_calls':driverload.word(r,12),'wrong_bytes':driverload.word(r,64),'canaries':r[66:68].hex(),'bios_reads':driverload.word(r,68),'dma_rejections':driverload.word(r,70),'cross_page_requests':driverload.word(r,72)}
                print(hex(low),key,captures[key],flush=True)
            rows.append({'physical_low':low,**captures,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()})
    (driverload.ROOT/f'build/dmaboundary-{args.tag}.json').write_text(json.dumps({'enforce_boundary':not args.observe_only,'cases':rows,'kernel_sha256':hashlib.sha256(args.kernel.read_bytes()).hexdigest()},indent=2)+'\n')
