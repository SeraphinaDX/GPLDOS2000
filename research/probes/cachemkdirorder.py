# SPDX-License-Identifier: GPL-3.0-only
"""Observe successful mkdir publication order and on-disk state at return."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from cacheprotectedmeta import assembly
from absolutecoherence import ROOT
from abstrace import instrument,decode
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    asm=instrument(assembly('mkdir'),drive=1,result_label='record')
    payload='--payload' in sys.argv
    if payload:
        asm=asm.replace('trace13:\npushf\n','''trace13:
pushf
cmp ah,3
jne root_payload_done
cmp dl,1
jne root_payload_done
cmp ch,0
jne root_payload_done
cmp dh,1
jne root_payload_done
cmp cl,2
jne root_payload_done
pusha
push ds
push cs
pop ds
mov si,offset root_payload_marker
mov cx,8
root_payload_prefix:
lodsb
out 0xe9,al
loop root_payload_prefix
push es
pop ds
mov si,bx
mov cx,64
root_payload_body:
lodsb
out 0xe9,al
loop root_payload_body
pop ds
popa
root_payload_done:
''',1)
        asm+='\nroot_payload_marker: .ascii "ROOTBUF!"\n'
    with tempfile.TemporaryDirectory(prefix='gpldos-mkdir-order-') as tmp:
        tmp=pathlib.Path(tmp);(tmp/'p.s').write_text(asm)
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        for native in [False,True]:
            media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
            for name,data in [('PMETA.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')]:disk.replace(name,data)
            if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
            a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('LOCK.DAT',b'O'*512,first_cluster=2);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
            output=boot(a,b'A> ' if native else b'META DONE',[('pmeta',b'META DONE')] if native else (),extra_image=b,extra_floppy_writable=True,command_prompt_suffix=None)
            stop=output.index(b'META DONE');words=struct.unpack('<6H',output[stop-12:stop]);after=b.read_bytes();final=Volume(after);entry=final.lookup('NEWDIR')
            assert not words[1]&1 and words[2]==0 and final.read_file('LOCK.DAT')==b'O'*512
            assert entry['attributes']&16 and entry['cluster']==3 and final.get(3)>=0xff8 and final.mirrors_equal()
            offset=final.cluster_offset(3);dot=after[offset:offset+64]
            assert dot[:11]==b'.          ' and dot[32:43]==b'..         ' and struct.unpack_from('<H',dot,26)[0]==3 and struct.unpack_from('<H',dot,58)[0]==0
            masked=bytearray(after)
            for start in [512,5120]:masked[start+3:start+6]=before[start+3:start+6]
            masked[offset:offset+512]=before[offset:offset+512];pos=entry['offset'];masked[pos:pos+32]=before[pos:pos+32]
            assert masked==before and media.read_bytes()==original and a.read_bytes()==disk.data
            rows.append({'runtime':'GPLDOS' if native else 'PC DOS','words':list(words),'bios_events':decode(output),'directory_cluster':3,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1]['runtime'],list(words),flush=True)
            if payload:
                buffers=[];cursor=0
                while (cursor:=output.find(b'ROOTBUF!',cursor))>=0:
                    data=output[cursor+8:cursor+72];assert len(data)==64
                    buffers.append(data.hex());cursor+=72
                rows[-1]['root_first_two_entries_hex']=buffers
            destination=candidate/('build/mkdir-order-payload.json' if payload else 'build/mkdir-order.json')
            destination.write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Successful FAT12 root mkdir, physical write order and final FAT/dot-entry/data constraints at return, stop before program exit'},indent=2)+'\n')


if __name__=='__main__':main()
