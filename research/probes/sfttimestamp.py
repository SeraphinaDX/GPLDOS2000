# SPDX-License-Identifier: GPL-3.0-only
"""Direct public-SFT timestamp edits, queries, refresh and close persistence."""
import pathlib,sys,tempfile,subprocess,json,hashlib,argparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
import driverload
from voldata import Volume


def program(dirty,explicit,reopen=False):
    base=driverload.output_program();a=base.index('mov dx,offset text\nmov ah,9\nstc');b=base.index('mov bx,word ptr [saved]',a)
    calls='''mov ah,0x30
int 0x21
cmp al,4
jb version_ready
mov word ptr [stride],59
version_ready:
mov dx,offset target
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [target_handle],ax
'''
    if dirty:calls+='mov bx,ax\nmov dx,offset payload\nmov cx,512\nmov ah,0x40\nint 0x21\njc failed\n'
    if explicit:calls+='mov bx,word ptr [target_handle]\nmov cx,0x645c\nmov dx,0x5822\nmov ax,0x5701\nint 0x21\njc failed\n'
    calls+='''mov bx,word ptr [target_handle]
call record
jc failed
mov word ptr es:[di+13],0x1234
mov word ptr es:[di+15],0x4321
mov bx,word ptr [target_handle]
mov ax,0x5700
int 0x21
jc failed
mov word ptr [results],cx
mov word ptr [results+2],dx
mov bx,word ptr [target_handle]
mov dx,offset scratch
mov cx,1
mov ah,0x3f
int 0x21
jc failed
mov bx,word ptr [target_handle]
mov ax,0x5700
int 0x21
jc failed
mov word ptr [results+4],cx
mov word ptr [results+6],dx
mov bx,word ptr [target_handle]
mov ah,0x3e
int 0x21
jc failed
'''
    if reopen:
        query=lambda offset:f'''mov bx,word ptr [other_handle]\nmov ax,0x5700\nint 0x21\njc failed\nmov word ptr [results+{offset}],cx\nmov word ptr [results+{offset+2}],dx\n'''
        insertion='mov dx,offset target\nmov ax,0x3d02\nint 0x21\njc failed\nmov word ptr [other_handle],ax\n'+query(8)
        calls=calls.replace('mov bx,word ptr [target_handle]\nmov ax,0x5700',insertion+'mov bx,word ptr [target_handle]\nmov ax,0x5700',1)
        calls+=query(12)+'mov bx,word ptr [other_handle]\nmov ah,0x3e\nint 0x21\njc failed\n'
    record=(driverload.ROOT/'tests/programs/sfttest.s').read_text().split('record:\n',1)[1].split('fail:\n',1)[0].replace('record_bad:\n    stc','record_bad:\n    stc')
    return (base[:a]+calls+base[b:]).replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40').replace('results: .space 24','results: .space 208')+'''
record:
'''+record+'''
stride: .word 53
index: .word 0
target_handle: .word 0
other_handle: .word 0
target: .asciz "FAULT.DAT"
scratch: .byte 0
payload: .fill 512,1,0xcc
'''

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--reopen',action='store_true');parser.add_argument('--kernel',type=pathlib.Path,required=True);parser.add_argument('--tag',default='observations');args=parser.parse_args();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-sfttimestamp-') as directory:
        tmp=pathlib.Path(directory);driver,_=driverload.build(tmp);ordinary=driverload.boot
        for dirty in (False,True):
            for explicit in (False,True):
                (tmp/'p.s').write_text(program(dirty,explicit,args.reopen));subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
                subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
                captures={};final={}
                try:
                    for native in (False,True):
                        def boot(image,expected,commands=(),**kwargs):
                            output=ordinary(image,expected,commands,**kwargs);v=Volume(image.read_bytes());e=v.lookup('FAULT.DAT');data=v.read_file('FAULT.DAT')
                            assert data==(b'\xcc'*512+b'Q'*512 if dirty else b'Q'*1024)
                            final['native' if native else 'reference']={k:e[k] for k in ['time','date','attributes']};return output
                        driverload.boot=boot
                        extra=[('FAULT.DAT',b'Q'*1024)]+([('KERNEL.SYS',args.kernel.read_bytes())] if native else [])
                        result,output=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS\r\n',tmp,driver,(tmp/'p.com').read_bytes(),extra);assert output==b''
                        captures['native' if native else 'reference']=[driverload.word(result,i) for i in range(0,16 if args.reopen else 8,2)]
                finally:driverload.boot=ordinary
                row={'reopen':args.reopen,'dirty':dirty,'explicit':explicit,'samples':captures,'final':final,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()};rows.append(row);print(row,flush=True)
    (driverload.ROOT/('build/sfttimestamp-'+args.tag+('-reopen' if args.reopen else '')+'.json')).write_text(json.dumps({'cases':rows,'kernel_sha256':hashlib.sha256(args.kernel.read_bytes()).hexdigest()},indent=2)+'\n')
