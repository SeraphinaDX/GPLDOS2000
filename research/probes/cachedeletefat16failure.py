# SPDX-License-Identifier: GPL-3.0-only
"""FAT16 multi-sector delete fault matrix, with exact permitted media changes."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from cacheprotectedmeta import assembly
from absolutecoherence import ROOT
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume
from fcbdeletes import partitioned


def probe(target,status=3):
    s=assembly('delete').replace('B:LOCK.DAT','C:LOCK.DAT')
    setup='''mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
''';s=s.replace('mov dx,offset filename\n',setup+'mov dx,offset filename\n',1).replace('record: .space 12','record: .space 14').replace('mov cx,12\nemit:','mov cx,14\nemit:',1)
    cylinder,remainder=divmod(target,1008);head,sector=divmod(remainder,63);cx=(cylinder<<8)|(sector+1)|((cylinder>>2)&0xc0)
    return s+f'''
fault13:
pushf
cmp dl,0x80
jne chain13
cmp ah,0x43
je extended13
cmp ah,3
jne chain13
cmp cx,{cx}
jne chain13
cmp dh,{head}
jne chain13
jmp reject13
extended13:
cmp dword ptr [si+8],{target}
jne chain13
cmp dword ptr [si+12],0
jne chain13
reject13:
inc word ptr cs:[record+12]
popf
mov ah,{status}
stc
retf 2
chain13:
popf
ljmp cs:[old13]
old13: .long 0
'''


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[];clusters=[2,258,514]
    status=next((int(x.split('=',1)[1],0) for x in sys.argv if x.startswith('--status=')),3)
    quick='--quick' in sys.argv
    volume=Volume(blank((ROOT/'build/boot.bin').read_bytes(),24));size=volume.spc*512;volume.add_file('LOCK.DAT',b'A'*size+b'B'*size+b'C'*size,first_cluster=2)
    for cluster in [2,5,8]:volume.put(cluster,0)
    for i,cluster in enumerate(clusters):
        volume.put(cluster,clusters[i+1] if i+1<len(clusters) else volume.eof);offset=volume.cluster_offset(cluster);volume.data[offset:offset+size]=bytes([65+i])*size
    volume.mirror();original_disk=bytes(partitioned(volume.data));start=63*512
    targets={'primary':64,'mirror':112,'root':63+volume.root_start}
    with tempfile.TemporaryDirectory(prefix='gpldos-fat16-delete-fault-') as tmp:
        tmp=pathlib.Path(tmp)
        for buffers in ([15] if quick else [1,15]):
            for case,target in (list(targets.items())[:1] if quick else targets.items()):
                (tmp/'p.s').write_text(probe(target,status))
                subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
                subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
                for native in [False,True]:
                    media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                    for name,data in [('PMETA.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',f'BUFFERS={buffers}\r\nFILES=40\r\n'.encode()),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')]:disk.replace(name,data)
                    if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                    a=tmp/'a.img';a.write_bytes(disk.data);c=tmp/'c.img';c.write_bytes(original_disk)
                    output=boot(a,b'A> ' if native else b'META DONE',[('pmeta',b'META DONE')] if native else (),hard_disk=c,hard_disk_readonly=False,hard_disk_geometry=(len(original_disk)//(1008*512),16,63),command_prompt_suffix=None)
                    stop=output.index(b'META DONE');words=struct.unpack('<7H',output[stop-14:stop]);assert words[1]&1 and words[2]>0 and words[6]>0,words
                    after=c.read_bytes();masked=bytearray(after);links=[]
                    for copy in range(2):
                        values=[]
                        for cluster in clusters:
                            offset=start+(volume.reserved+copy*volume.fat_sectors)*512+cluster*2;values.append(struct.unpack_from('<H',after,offset)[0]);masked[offset:offset+2]=original_disk[offset:offset+2]
                        links.append(values)
                    root=start+volume.root_start*512;deleted=after[root];masked[root]=original_disk[root]
                    assert masked==original_disk and a.read_bytes()==disk.data and media.read_bytes()==original
                    rows.append({'runtime':'GPLDOS' if native else 'PC DOS','buffers':buffers,'case':case,'words':list(words),'fat_links':links,'directory_first_byte':deleted,'disk_sha256':hashlib.sha256(after).hexdigest(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1],flush=True)
                    (candidate/(f'build/delete-fat16-status-{status:02x}.json' if quick or status!=3 else 'build/delete-fat16-failures.json')).write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Persistent BIOS03 at primary/mirror/root during three-sector FAT16 delete, BUFFERS1/15, Fail action; exact permitted whole-disk mutations'},indent=2)+'\n')


if __name__=='__main__':main()
