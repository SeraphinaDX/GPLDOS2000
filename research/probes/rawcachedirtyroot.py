# SPDX-License-Identifier: GPL-3.0-only
"""Interleave DOS attribute update and raw root access with BIOS tracing."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from rawcacheroot import assembly as root_assembly
from absolutecoherence import ROOT
from abstrace import instrument,decode
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def assembly(packet,attribute):
    s=root_assembly(packet,attribute)
    setup='''mov al,11
out 0xe9,al
mov dx,offset filename
mov cx,0x22
mov ax,0x4301
int 0x21
jc fail
mov al,12
out 0xe9,al
'''
    for value in [11,12]:
        marker=''.join(f'mov al,{b}\nout 0xe9,al\n' for b in b'PHASE!'+bytes([value]))
        setup=setup.replace(f'mov al,{value}\nout 0xe9,al\n',marker)
    s=s.replace('mov word ptr [packet+8],cs\n',setup+'mov word ptr [packet+8],cs\n',1)
    s=s.replace(f'or byte ptr [buffer+{attribute}],2\n',f'''xor ax,ax
mov al,byte ptr [buffer+{attribute}]
mov word ptr [record+6],ax
and byte ptr [buffer+{attribute}],0xfd
''',1)
    s=s.replace('record: .space 6','record: .space 8').replace('mov cx,6\nemit:','mov cx,8\nemit:',1)
    return instrument(s,drive=1,result_label='record')


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('ROOT.DAT',b'O'*512,first_cluster=2);before=bytes(volume.data);entry=volume.lookup('ROOT.DAT')['offset'];attribute=entry%512+11
    with tempfile.TemporaryDirectory(prefix='gpldos-dirty-root-') as tmp:
        tmp=pathlib.Path(tmp)
        for packet in [False,True]:
            (tmp/'p.s').write_text(assembly(packet,attribute))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('RROOT.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRROOT.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                a=tmp/'a.img';a.write_bytes(disk.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'ROOT DONE',[('rroot',b'ROOT DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
                stop=output.index(b'ROOT DONE');words=struct.unpack('<4H',output[stop-8:stop]);assert words==(32,32,32,34),words
                assert b.read_bytes()==before and a.read_bytes()==disk.data and media.read_bytes()==original
                events=[];cursor=0
                while (cursor:=output.find(b'BIOS13!',cursor))>=0:
                    event=decode(output[cursor:cursor+42])[0];marker=output.rfind(b'PHASE!',0,cursor);event['phase']=output[marker+6] if marker>=0 else 0;events.append(event);cursor+=42
                row={'runtime':'GPLDOS' if native else 'PC DOS','packet':packet,'query_and_raw_attribute_words':list(words),'bios_events':events,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()};rows.append(row);print(row['runtime'],packet,list(words),flush=True)
                (candidate/'build/raw-cache-dirty-root.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'AH4301 sets hidden; raw read sees it; raw write clears it; AH4300 after/reset sees cleared; exact final media identity, BIOS trace retained'},indent=2)+'\n')


if __name__=='__main__':main()
