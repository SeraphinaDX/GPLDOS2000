# SPDX-License-Identifier: GPL-3.0-only
"""Observe mkdir remnants after faults at each post-placeholder write stage."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from cacheprotectedmeta import assembly
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def instrument(case):
    s=assembly('mkdir');setup='''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
'''
    s=s.replace('mov dx,offset folder\n',setup+'mov dx,offset folder\n',1)
    cx,head={'fat1':(2,0),'fat2':(11,0),'data':(17,1),'parent':(2,1)}[case]
    select='''cmp word ptr es:[bx+32+26],3
jne chain13
''' if case=='parent' else ''
    return s+f'''
fault13:
pushf
cmp dl,1
jne chain13
cmp ah,3
jne chain13
cmp ch,0
jne chain13
cmp dh,{head}
jne chain13
cmp cl,{cx}
jne chain13
{select}popf
mov ah,3
stc
retf 2
chain13:
popf
ljmp cs:[old13]
old13: .long 0
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix='gpldos-mkdir-fault-') as tmp:
        tmp=pathlib.Path(tmp)
        for case in ['fat1','fat2','data','parent']:
            (tmp/'p.s').write_text(instrument(case))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('PMETA.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('LOCK.DAT',b'O'*512,first_cluster=2);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'META DONE',[('pmeta',b'META DONE')] if native else (),extra_image=b,extra_floppy_writable=True,command_prompt_suffix=None)
                stop=output.index(b'META DONE');words=struct.unpack('<6H',output[stop-12:stop]);after=b.read_bytes();final=Volume(after)
                assert final.read_file('LOCK.DAT')==b'O'*512
                masked=bytearray(after)
                for start in [512,5120]:masked[start+3:start+6]=before[start+3:start+6]
                masked[34*512:35*512]=before[34*512:35*512];pos=19*512+32;masked[pos:pos+32]=before[pos:pos+32]
                assert masked==before and a.read_bytes()==disk.data and media.read_bytes()==original
                row={'runtime':'GPLDOS' if native else 'PC DOS','case':case,'words':list(words),'root_entry_hex':after[pos:pos+32].hex(),'fat1_cluster3':final.get(3),'fat2_packed23_hex':after[5120+3:5120+6].hex(),'data_prefix_hex':after[34*512:34*512+64].hex(),'data_sector_sha256':hashlib.sha256(after[34*512:35*512]).hexdigest(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()};rows.append(row);print(row,flush=True)
                (candidate/'build/mkdir-failure-stages.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Persistent BIOS03 at FAT1/FAT2/new-directory/final-parent writes with Fail; physical remnants at return, no exit cleanup claim'},indent=2)+'\n')


if __name__=='__main__':main()
