# SPDX-License-Identifier: GPL-3.0-only
"""Raw overwrite of pending dirty FAT must survive file close."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT
from abstrace import instrument,decode
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def phase(value):return ''.join(f'mov al,{byte}\nout 0xe9,al\n' for byte in b'PHASE!'+bytes([value]))


from rawcachependingfat import assembly as pending_assembly


def assembly(packet):
    s=pending_assembly(packet)
    overwrite="and word ptr [buffer+3],0xf000\nor word ptr [buffer+3],4\n"
    for lba in [1,10]:
        overwrite+=f"""mov word ptr [packet+8],cs
mov ax,1
mov bx,{'offset packet' if packet else 'offset buffer'}
mov cx,{65535 if packet else 1}
mov dx,{lba}
mov word ptr [packet],{lba}
push 0x0203
popf
int 38
pop dx
jc fail
"""
    # The final read must target the primary FAT again in packet mode.
    overwrite+="mov word ptr [packet],1\n"
    return s.replace(phase(21),overwrite+phase(21),1)


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-pending-fat-') as tmp:
        tmp=pathlib.Path(tmp)
        for packet in [False,True]:
            (tmp/'p.s').write_text(assembly(packet))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('PFAT.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPFAT.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('GROW.DAT',b'A'*512,first_cluster=2);volume.add_file('DONOR.DAT',b'Q'*512,first_cluster=4);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'PFAT DONE',[('pfat',b'PFAT DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
                stop=output.index(b'PFAT DONE');values=struct.unpack('<2H',output[stop-4:stop]);after=b.read_bytes();final=Volume(after)
                observation={'runtime':'GPLDOS' if native else 'PC DOS','packet':packet,'raw_links':list(values),'final_link':final.get(2),'file_sha256':hashlib.sha256(final.read_file('GROW.DAT')).hexdigest()}
                (candidate/'build'/f'overwrite-fat-observation-{native}-{packet}.json').write_text(json.dumps(observation,indent=2)+'\n')
                assert final.read_file('GROW.DAT')==b'A'*512+b'Q' and final.get(2)==4 and final.get(3)>=0xff8 and final.mirrors_equal()
                for cluster in range(4,final.clusters+2):assert final.get(cluster)==volume.get(cluster)
                masked=bytearray(after)
                for start in [512,5120]:masked[start+3:start+6]=before[start+3:start+6]
                masked[34*512:35*512]=before[34*512:35*512];entry=volume.lookup('GROW.DAT')['offset'];masked[entry+22:entry+32]=before[entry+22:entry+32]
                assert masked==before and a.read_bytes()==disk.data and media.read_bytes()==original
                events=[];cursor=0
                while (cursor:=output.find(b'BIOS13!',cursor))>=0:
                    event=decode(output[cursor:cursor+42])[0];marker=output.rfind(b'PHASE!',0,cursor);event['phase']=output[marker+6] if marker>=0 else 0;events.append(event);cursor+=42
                rows.append({'runtime':'GPLDOS' if native else 'PC DOS','packet':packet,'fat_link_before_after_close':list(values),'bios_events':events,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1]['runtime'],packet,list(values),flush=True)
                (candidate/'build/raw-cache-overwrite-fat.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Pending FAT link read then raw remap2->4 in both FAT copies; close must preserve raw remap; deliberate donor crosslink on disposable image'},indent=2)+'\n')


if __name__=='__main__':main()
