# SPDX-License-Identifier: GPL-3.0-only
"""Observe FAT metadata after file extension, before close, with physical trace."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT
from abstrace import instrument,decode
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def phase(value):return ''.join(f'mov al,{byte}\nout 0xe9,al\n' for byte in b'PHASE!'+bytes([value]))


def assembly(packet):
    def raw(offset):return f'''mov word ptr [packet+8],cs
mov ax,1
mov bx,{'offset packet' if packet else 'offset buffer'}
mov cx,{65535 if packet else 1}
mov dx,1
push 0x0203
popf
int 37
pop dx
jc fail
mov ax,word ptr [buffer+3]
and ax,0xfff
mov word ptr [record+{offset}],ax
'''
    s='''.intel_syntax noprefix
.code16
.global _start
_start:
cld
mov dx,offset filename
mov ax,0x3d02
int 0x21
jc fail
mov word ptr [handle],ax
mov bx,ax
xor cx,cx
mov dx,512
mov ax,0x4200
int 0x21
jc fail
'''+phase(11)+'''mov bx,word ptr [handle]
mov dx,offset changed
mov cx,1
mov ah,0x40
int 0x21
jc fail
cmp ax,1
jne fail
'''+phase(20)+raw(0)+phase(21)+'''mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jc fail
'''+phase(22)+raw(2)+'''mov si,offset record
mov cx,4
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,9
emit_done:
lodsb
out 0xe9,al
loop emit_done
mov ax,0x4c00
int 0x21
fail:
mov si,offset failure
mov cx,9
jmp emit_done
filename: .asciz "B:GROW.DAT"
changed: .byte 'Z'
handle: .word 0
record: .space 4
packet: .word 1,0,1,buffer,0
buffer: .space 512
done: .ascii "PFAT DONE"
failure: .ascii "PFAT FAIL"
'''
    return instrument(s,drive=1,result_label='record')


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
                a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('GROW.DAT',b'A'*512,first_cluster=2);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'PFAT DONE',[('pfat',b'PFAT DONE')] if native else (),extra_image=b,extra_floppy_writable=True)
                stop=output.index(b'PFAT DONE');values=struct.unpack('<2H',output[stop-4:stop]);after=b.read_bytes();final=Volume(after)
                assert final.read_file('GROW.DAT')==b'A'*512+b'Z' and final.get(2)==3 and final.get(3)>=0xff8 and final.mirrors_equal()
                for cluster in range(4,final.clusters+2):assert final.get(cluster)==volume.get(cluster)
                masked=bytearray(after)
                for start in [512,5120]:masked[start+3:start+6]=before[start+3:start+6]
                masked[34*512:35*512]=before[34*512:35*512];entry=volume.lookup('GROW.DAT')['offset'];masked[entry+22:entry+32]=before[entry+22:entry+32]
                assert masked==before and a.read_bytes()==disk.data and media.read_bytes()==original
                events=[];cursor=0
                while (cursor:=output.find(b'BIOS13!',cursor))>=0:
                    event=decode(output[cursor:cursor+42])[0];marker=output.rfind(b'PHASE!',0,cursor);event['phase']=output[marker+6] if marker>=0 else 0;events.append(event);cursor+=42
                rows.append({'runtime':'GPLDOS' if native else 'PC DOS','packet':packet,'fat_link_before_after_close':list(values),'bios_events':events,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1]['runtime'],packet,list(values),flush=True)
                (candidate/'build/raw-cache-pending-fat.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Extend existing FAT12 file512->513; classic/packet raw FAT read before/after close; physical phases and final data/FAT constraints'},indent=2)+'\n')


if __name__=='__main__':main()
