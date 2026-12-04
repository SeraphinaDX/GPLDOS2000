# SPDX-License-Identifier: GPL-3.0-only
"""Observe delete remnants after faults at each post-placeholder write stage."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from cacheprotectedmeta import assembly
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def instrument(case):
    s=assembly('delete');setup='''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
'''
    s=s.replace('mov dx,offset filename\n',setup+'mov dx,offset filename\n',1)
    cx,head={'fat1':(2,0),'fat2':(11,0),'parent':(2,1)}[case]
    select=''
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


def trace_assembly(s,native):
    logger="""mov word ptr cs:[request],ax
mov word ptr cs:[request+2],cx
mov word ptr cs:[request+4],dx
pusha
push ds
push cs
pop ds
mov si,offset request_marker
mov cx,6
request_prefix:
lodsb
out 0xe9,al
loop request_prefix
mov si,offset request
mov cx,6
request_body:
lodsb
out 0xe9,al
loop request_body
pop ds
popa
"""
    s=s.replace('fault13:\npushf\n','fault13:\npushf\n'+logger,1)
    s+='\nrequest: .space 6\nrequest_marker: .ascii "DEL13!"\n'
    if not native:
        count="""pusha
push es
push ds
mov ah,0x52
int 0x21
push es
pop ds
lds si,dword ptr [0x6d]
mov bx,si
xor cx,cx
count_next:
inc cx
mov si,word ptr [si]
cmp si,bx
je count_done
cmp cx,256
jb count_next
mov cx,0xffff
count_done:
mov word ptr cs:[reference_count],cx
pop ds
pop es
popa
mov si,offset count_marker
mov cx,9
count_prefix:
lodsb
out 0xe9,al
loop count_prefix
mov ax,word ptr [reference_count]
out 0xe9,al
mov al,ah
out 0xe9,al
"""
        s=s.replace('cld\n','cld\n'+count,1)
        s+='\nreference_count: .word 0\ncount_marker: .ascii "BUFCOUNT!"\n'
    return s


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[]
    trace='--trace' in sys.argv
    boundary='--boundary' in sys.argv
    buffers=1 if '--one-buffer' in sys.argv else 15
    cluster=341 if boundary else 2
    suffix=('-boundary' if boundary else '')+('-one-buffer' if buffers==1 else '')+('-trace' if trace else '')
    with tempfile.TemporaryDirectory(prefix='gpldos-mkdir-fault-') as tmp:
        tmp=pathlib.Path(tmp)
        for case in ['fat1','fat2','parent']:
            (tmp/'p.s').write_text(instrument(case))
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                if trace:
                    (tmp/'p.s').write_text(trace_assembly(instrument(case),native))
                    subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
                    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('PMETA.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',f'BUFFERS={buffers}\r\nFILES=40\r\n'.encode()),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                a=tmp/'a.img';a.write_bytes(disk.data);volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('LOCK.DAT',b'O'*512,first_cluster=cluster);before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'META DONE',[('pmeta',b'META DONE')] if native else (),extra_image=b,extra_floppy_writable=True,command_prompt_suffix=None)
                stop=output.index(b'META DONE');words=struct.unpack('<6H',output[stop-12:stop]);after=b.read_bytes();final=Volume(after)
                assert after[(cluster+31)*512:(cluster+32)*512]==b'O'*512
                masked=bytearray(after)
                for start in [512,5120]:
                    offset=cluster*3//2;masked[start+offset:start+offset+2]=before[start+offset:start+offset+2]
                pos=19*512;masked[pos:pos+32]=before[pos:pos+32]
                assert masked==before and a.read_bytes()==disk.data and media.read_bytes()==original
                row={'runtime':'GPLDOS' if native else 'PC DOS','case':case,'words':list(words),'root_entry_hex':after[pos:pos+32].hex(),'fat1_target':final.get(cluster),'fat2_packed23_hex':after[5120+cluster*3//2:5120+cluster*3//2+2].hex(),'data_prefix_hex':after[34*512:34*512+64].hex(),'data_sector_sha256':hashlib.sha256(after[34*512:35*512]).hexdigest(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()};rows.append(row);print(row,flush=True)
                if trace:
                    requests=[];cursor=0
                    while (cursor:=output.find(b'DEL13!',cursor))>=0:
                        requests.append(list(struct.unpack('<3H',output[cursor+6:cursor+12])));cursor+=12
                    row['bios_AX_CX_DX']=requests
                    if not native:
                        pos=output.index(b'BUFCOUNT!');row['actual_buffer_count']=struct.unpack('<H',output[pos+9:pos+11])[0]
                (candidate/('build/delete-failure-stages'+suffix+'.json')).write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'configured_buffers':buffers,'target_cluster':cluster,'scope':'Persistent BIOS03 at FAT1/FAT2/parent writes with Fail; physical remnants at return, no exit cleanup claim'},indent=2)+'\n')


if __name__=='__main__':main()
