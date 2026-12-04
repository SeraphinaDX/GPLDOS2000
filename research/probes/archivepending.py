# SPDX-License-Identifier: GPL-3.0-only
"""Archive visibility and explicit attributes across overwrite/alias closes."""
import pathlib,sys,tempfile,subprocess,json,hashlib,argparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
import driverload
from voldata import Volume


def program(attribute,alias,after_close=False,timestamp=False):
    calls='''mov dx,offset target
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [target_handle],ax
'''
    if alias:calls+='mov bx,ax\nmov ah,0x45\nint 0x21\njc failed\nmov word ptr [alias_handle],ax\n'
    calls+='''mov bx,word ptr [target_handle]
mov dx,offset payload
mov cx,512
mov ah,0x40
int 0x21
jc failed
cmp ax,512
jne failed
'''
    def query(offset):
        return f'''mov dx,offset target
mov ax,0x4300
int 0x21
jc failed
mov word ptr [results+{offset}],cx
'''
    calls+=query(0)
    if attribute is not None and not after_close:
        calls+=f'mov dx,offset target\nmov cx,{attribute}\nmov ax,0x4301\nint 0x21\njc failed\n'
    if timestamp:
        calls+='mov bx,word ptr [target_handle]\nmov cx,0x645c\nmov dx,0x5822\nmov ax,0x5701\nint 0x21\njc failed\n'
    calls+=query(2)
    # Force refresh of an existing SFT before the close; the written data must
    # remain readable and pending state must survive.
    calls+='''mov bx,word ptr [target_handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
jc failed
mov dx,offset scratch
mov cx,1
mov ah,0x3f
int 0x21
jc failed
cmp byte ptr [scratch],0xcc
jne failed
'''+query(4)+'''mov bx,word ptr [target_handle]
mov ah,0x3e
int 0x21
jc failed
'''+query(6)
    if attribute is not None and after_close:
        calls+=f'mov dx,offset target\nmov cx,{attribute}\nmov ax,0x4301\nint 0x21\njc failed\n'
    if alias:
        calls+='''mov bx,word ptr [alias_handle]
mov ah,0x3e
int 0x21
jc failed
'''
    calls+=query(8)
    source=driverload.output_program();a=source.index('mov dx,offset text\nmov ah,9\nstc');b=source.index('mov bx,word ptr [saved]',a)
    return (source[:a]+calls+source[b:]).replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40').replace('results: .space 24','results: .space 208')+'''
target: .asciz "FAULT.DAT"
target_handle: .word 0
alias_handle: .word 0
scratch: .byte 0
payload: .fill 512,1,0xcc
'''


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--timestamp',action='store_true');parser.add_argument('--after-first-close',action='store_true');parser.add_argument('--tag',default='observations');parser.add_argument('--kernel',type=pathlib.Path,required=True);args=parser.parse_args();assert not (args.timestamp and args.after_first_close);rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-archivepending-') as directory:
        tmp=pathlib.Path(directory);driver,_=driverload.build(tmp);ordinary=driverload.boot
        for attribute in (None,0,2,1):
            for alias in (False,True):
                (tmp/'p.s').write_text(program(attribute,alias,args.after_first_close,args.timestamp));subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
                subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
                captures={};final={}
                for native in (False,True):
                    def boot(image,expected,commands=(),**kwargs):
                        v=Volume(image.read_bytes());entry=v.lookup('FAULT.DAT');v.data[entry['offset']+11]=0;image.write_bytes(v.data)
                        output=ordinary(image,expected,commands,**kwargs)
                        v=Volume(image.read_bytes());data=v.read_file('FAULT.DAT');final['native' if native else 'reference']={'attributes':v.lookup('FAULT.DAT')['attributes'],**({'time':v.lookup('FAULT.DAT')['time'],'date':v.lookup('FAULT.DAT')['date']} if args.timestamp else {}),'sha256':hashlib.sha256(data).hexdigest()}
                        assert data==b'\xcc'*512+b'Q'*512
                        return output
                    driverload.boot=boot
                    extra=[('FAULT.DAT',b'Q'*1024)]+([('KERNEL.SYS',args.kernel.read_bytes())] if native else [])
                    result,output=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS\r\n',tmp,driver,(tmp/'p.com').read_bytes(),extra)
                    assert output==b''
                    captures['native' if native else 'reference']=[driverload.word(result,i) for i in range(0,10,2)]
                driverload.boot=ordinary
                row={'timestamp':args.timestamp,'after_first_close':args.after_first_close,'attribute':attribute,'alias':alias,'samples':captures,'final':final,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()};rows.append(row);print(row,flush=True)
    (driverload.ROOT/('build/archivepending-'+args.tag+('-afterclose' if args.after_first_close else '')+('-timestamp' if args.timestamp else '')+'.json')).write_text(json.dumps({'cases':rows,'kernel_sha256':hashlib.sha256(args.kernel.read_bytes()).hexdigest()},indent=2)+'\n')
