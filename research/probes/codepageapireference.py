# SPDX-License-Identifier: GPL-3.0-only
"""Observe default code-page query and absent-NLS set/subfunction results."""
import argparse,contextlib,io,json,struct,subprocess,tempfile
from pathlib import Path
from commandmatrix import ROOT,run


def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--nls-response',type=int,choices=[0,1,2,65]);a=p.parse_args()
    calls=[(0x6601,0x1234,0x9abc),(0x6602,437,437),(0x6602,850,437),
           (0x6600,0x1234,0x9abc),(0x6603,0x1234,0x9abc),(0x6601,0x1234,0x9abc)]
    source='.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    if a.nls_response is not None:
        source+='''mov ax,0x352f
int 0x21
mov word ptr [old2f],bx
mov word ptr [old2f+2],es
mov dx,offset nls_hook
mov ax,0x252f
int 0x21
'''
    for i,(ax,bx,dx) in enumerate(calls):
        source+=f'''mov ax,{ax}
mov bx,{bx}
mov cx,0x5678
mov dx,{dx}
int 0x21
mov word ptr [results+{i*10}],ax
mov word ptr [results+{i*10+2}],bx
mov word ptr [results+{i*10+4}],cx
mov word ptr [results+{i*10+6}],dx
pushf
pop ax
and ax,1
mov word ptr [results+{i*10+8}],ax
'''
    source+='mov dx,offset results\nmov cx,60\nmov bx,1\nmov ah,0x40\nint 0x21\n'
    if a.nls_response is not None:
        source+='''mov dx,offset hook_log
mov cx,word ptr [log_cursor]
sub cx,offset hook_log
mov bx,1
mov ah,0x40
int 0x21
push ds
lds dx,dword ptr [old2f]
mov ax,0x252f
int 0x21
pop ds
'''
    source+='mov ax,0x4c00\nint 0x21\nresults: .space 60\n'
    if a.nls_response is not None:
        source+='''nls_hook:
cmp ax,0x1400
je log_nls
cmp ax,0x1401
jne chain_nls
log_nls:
push di
push ax
mov di,word ptr cs:[log_cursor]
mov word ptr cs:[di],ax
mov word ptr cs:[di+2],bx
mov word ptr cs:[di+4],cx
mov word ptr cs:[di+6],dx
mov ax,word ptr [si+0x48]
mov word ptr cs:[di+8],ax
mov ax,word ptr [si+0x68]
mov word ptr cs:[di+10],ax
mov ax,word ptr [si+0x6a]
mov word ptr cs:[di+12],ax
add di,14
mov word ptr cs:[log_cursor],di
pop ax
pop di
cmp ax,0x1400
jne nls_select
mov al,0xff
iret
nls_select:
'''+('mov word ptr [si+0x6a],bx\n' if a.nls_response==0 else '')+f'''mov al,{a.nls_response}
iret
chain_nls:
ljmp cs:[old2f]
old2f: .long 0
log_cursor: .word hook_log
hook_log: .space 512
'''
    artifacts=ROOT/'build'/f'{a.stem}-artifacts';artifacts.mkdir(exist_ok=True);(artifacts/'probe.s').write_text(source)
    with tempfile.TemporaryDirectory(prefix='codepage-api-') as t:
        w=Path(t);(w/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes();(artifacts/'probe.com').write_bytes(data)
    with contextlib.redirect_stdout(io.StringIO()):
        report=run([dict(name='codepage-api',body='CPAPI.COM')],a.stem,clone=not a.native,
            runtime='PC DOS' if a.native else 'GPL-DOS',files={'CPAPI.COM':data},capture_stderr=True,
            target_path=None if a.native else a.package/'COMMAND.COM',image_path=None if a.native else a.package/'gpldos-boot.img')
    raw=bytes.fromhex(report['cases'][0]['output_hex']);assert len(raw)>=60 and (len(raw)-60)%14==0
    rows=[dict(request=list(call),**dict(zip(('ax','bx','cx','dx','carry'),struct.unpack_from('<5H',raw,i*10)))) for i,call in enumerate(calls)]
    report['api_results']=rows
    report['hook_results']=[dict(zip(('ax','bx','cx','dx','system_page','country','active_page'),struct.unpack_from('<7H',raw,i))) for i in range(60,len(raw),14)]
    report['nls_response']=a.nls_response
    suffix='reference' if a.native else 'clone-gpldos';(ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(rows)


if __name__=='__main__':main()
