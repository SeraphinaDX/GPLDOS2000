# SPDX-License-Identifier: GPL-3.0-only
"""Block-read Abort cleanup observed from an EXEC parent."""
import pathlib,sys,tempfile,subprocess,json,hashlib,argparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
import driverload,driverabort,blockcritical
from reference import Fat12
from voldata import Volume


def assemble(tmp,name,source):
    (tmp/f'{name}.s').write_text(source)
    subprocess.run(['as','--32','-o',str(tmp/f'{name}.o'),str(tmp/f'{name}.s')],check=True)
    subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/f'{name}.com'),str(tmp/f'{name}.o')],check=True)
    return (tmp/f'{name}.com').read_bytes()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--metadata-read',action='store_true');parser.add_argument('--report-tag',default='candidate');parser.add_argument('--metadata',action='store_true');parser.add_argument('--write',action='store_true');parser.add_argument('--kernel',type=pathlib.Path,required=True);args=parser.parse_args();args.metadata=args.metadata or args.metadata_read;args.write=args.write or args.metadata
    with tempfile.TemporaryDirectory(prefix='gpldos-blockabort-') as t:
        tmp=pathlib.Path(t);driver,_=driverload.build(tmp)
        s=driverload.output_program().replace('results: .space 24','results: .space 208').replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40');a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
        tail=blockcritical.TAIL.replace('mov al,3\niret','''push es
pushf
cli
xor ax,ax
mov es,ax
mov eax,dword ptr cs:[old13]
mov dword ptr es:[0x4c],eax
popf
pop es
mov al,2
iret''',1)
        body=blockcritical.ASM
        if args.write:body=body.replace('mov ax,0x3d00','mov ax,0x3d02',1).replace('mov ah,0x3f','mov ah,0x40',1);tail=tail.replace('cmp ah,2','cmp ah,3',1)
        if args.metadata:
            tail=tail.replace('mov ah,0x10','mov ah,4' if args.metadata_read else 'mov ah,3',1)
            if args.metadata_read:tail=tail.replace('cmp ah,3','cmp ah,2',1).replace('fault13:\n','fault13:\ncmp byte ptr cs:[fault_enabled],0\nje chain13\n',1)+'\nfault_enabled: .byte 0\n'
            ending='mov bx,word ptr [fault_handle]\nmov ah,0x3e\nint 0x21\n'
            close=ending
            if args.metadata_read:close='mov bx,word ptr [fault_handle]\nmov dx,offset faultbuffer\nmov cx,1\nmov ah,0x3f\nint 0x21\njc failed\nmov byte ptr [fault_enabled],1\n'+ending
            assert body.endswith(ending);body=body[:-len(ending)];body=body.replace('push ds\nlds dx,dword ptr [old13]',close+'push ds\nlds dx,dword ptr [old13]',1)
            begin=tail.index('cmp ch,byte ptr cs:[target_cylinder]');end=tail.index('pop bx\npop ax\ninc word ptr',begin)
            tail=tail[:begin]+'''cmp ch,0
jne unmatched13
cmp dh,1
jne unmatched13
mov bl,cl
and bl,63
cmp bl,2
jb unmatched13
cmp bl,15
ja unmatched13
'''+tail[end:]
        if args.metadata:
            mark=lambda ch:f"push ax\nmov al,'{ch}'\nout 0xe9,al\npop ax\n"
            body=mark('C')+body
            body=body.replace('mov bx,word ptr [fault_handle]\nmov ah,0x3e',mark('K')+'mov bx,word ptr [fault_handle]\nmov ah,0x3e',1)
            tail=tail.replace('fault24:\n','fault24:\n'+mark('E'),1).replace('mov al,2\niret',mark('A')+'mov al,2\niret',1)
        child=assemble(tmp,'child',(s[:a]+body+s[b:])+tail)
        parent=assemble(tmp,'parent',driverabort.program());ordinary=driverload.boot;captures={};targets={}
        def targeted_boot(image,expected,commands=(),**kwargs):
            v=Volume(image.read_bytes());entry=v.lookup('FAULT.DAT');lba=v.cluster_offset(entry['cluster'])//v.bps
            cylinder,rem=divmod(lba,36);head,sector=divmod(rem,18)
            app=v.read_file('DFAIL.COM');marker=b'GLFAULT!'+bytes([0x55,0x66,0x77]);assert app.count(marker)==1
            app=app.replace(marker,b'GLFAULT!'+bytes([cylinder,head,sector+1]));disk=Fat12(image.read_bytes());disk.replace('DFAIL.COM',app);image.write_bytes(disk.data)
            targets['native' if native else 'reference']={'lba':lba,'patched_child_sha256':hashlib.sha256(app).hexdigest()}
            try:return ordinary(image,expected,commands,**kwargs)
            except Exception:
                pathlib.Path('/tmp/gpldos-metaabort-'+('native' if native else 'reference')+'.img').write_bytes(image.read_bytes())
                raise
        driverload.boot=targeted_boot
        try:
            for native in (False,True):
                extra=[('DFAIL.COM',child),('DGOOD.COM',bytes.fromhex('b8074ccd21')),('FAULT.DAT',b'Q'*4096)]+([('KERNEL.SYS',args.kernel.read_bytes())] if native else [])
                config=b'DEVICE=A:\\GLTEST.SYS\r\n'+(b'BUFFERS=1\r\n' if args.metadata_read else b'')
                r,output=driverload.run(native,config,tmp,driver,parent,extra)
                key='native' if native else 'reference';captures[key]=r.hex();print(key,r[:16].hex(),flush=True)
                assert r[:12]==bytes.fromhex('000200000000010007000000'),r.hex()
                assert r[12:14]==r[14:16],r.hex()
                assert output==b''
        finally:driverload.boot=ordinary
        assert captures['native'][:32]==captures['reference'][:32]
        report={'status':'passed','captures':captures,'targets':targets,'kernel_sha256':hashlib.sha256(args.kernel.read_bytes()).hexdigest(),'parent_sha256':hashlib.sha256(parent).hexdigest(),'child_template_sha256':hashlib.sha256(child).hexdigest(),'driver_sha256':hashlib.sha256(driver).hexdigest(),'metadata_read':args.metadata_read,'metadata':args.metadata,'write':args.write,'scope':'data/metadata critical Abort, one-shot status, INT24 restoration, idle flags, SFT reclamation and subsequent EXEC; child restores its own INT13 hook before Abort'}
        (driverload.ROOT/('build/blockabort'+('-metadataread' if args.metadata_read else ('-metadata' if args.metadata else ('-write' if args.write else '')))+'-'+args.report_tag+'.json')).write_text(json.dumps(report,indent=2)+'\n')
