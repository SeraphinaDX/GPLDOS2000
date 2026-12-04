# SPDX-License-Identifier: GPL-3.0-only
"""Delete a FAT16 chain spanning three FAT sectors under low/normal buffers."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from cacheprotectedmeta import assembly
from absolutecoherence import ROOT
from abstrace import instrument,decode
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume
from fcbdeletes import partitioned


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[];clusters=[2,258,514]
    asm=instrument(assembly('delete').replace('B:LOCK.DAT','C:LOCK.DAT'),drive=0x80,result_label='record')
    volume=Volume(blank((ROOT/'build/boot.bin').read_bytes(),24));size=volume.spc*512
    volume.add_file('LOCK.DAT',b'A'*size+b'B'*size+b'C'*size,first_cluster=2)
    for cluster in [2,5,8]:volume.put(cluster,0)
    for i,cluster in enumerate(clusters):
        volume.put(cluster,clusters[i+1] if i+1<len(clusters) else volume.eof)
        offset=volume.cluster_offset(cluster);volume.data[offset:offset+size]=bytes([65+i])*size
    volume.mirror();original_disk=bytes(partitioned(volume.data));start=63*512
    with tempfile.TemporaryDirectory(prefix='gpldos-delete-fat16-') as tmp:
        tmp=pathlib.Path(tmp);(tmp/'p.s').write_text(asm)
        subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
        for buffers in [1,15]:
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('PMETA.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',f'BUFFERS={buffers}\r\nFILES=40\r\n'.encode()),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                a=tmp/'a.img';a.write_bytes(disk.data);c=tmp/'c.img';c.write_bytes(original_disk)
                output=boot(a,b'A> ' if native else b'META DONE',[('pmeta',b'META DONE')] if native else (),hard_disk=c,hard_disk_readonly=False,hard_disk_geometry=(len(original_disk)//(1008*512),16,63),command_prompt_suffix=None)
                stop=output.index(b'META DONE');words=struct.unpack('<6H',output[stop-12:stop]);assert not words[1]&1 and words[2]==0,words
                expected=bytearray(original_disk)
                for copy in range(2):
                    for cluster in clusters:
                        offset=start+(volume.reserved+copy*volume.fat_sectors)*512+cluster*2;expected[offset:offset+2]=bytes(2)
                expected[start+volume.root_start*512]=0xe5
                assert c.read_bytes()==expected and a.read_bytes()==disk.data and media.read_bytes()==original
                rows.append({'runtime':'GPLDOS' if native else 'PC DOS','buffers':buffers,'words':list(words),'bios_events':decode(output),'disk_sha256':hashlib.sha256(c.read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()});print(rows[-1]['runtime'],buffers,list(words),flush=True)
                (candidate/'build/delete-fat16-chain.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'chain':clusters,'scope':'Successful deletion of three-cluster FAT16 chain across FAT sectors1/2/3, configuredBUFFERS1/15, exact whole-disk changes; stop at return'},indent=2)+'\n')


if __name__=='__main__':main()
