# SPDX-License-Identifier: GPL-3.0-only
"""Raw A: access must not consume dirty B: data with the same LBA."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile
from absolutecoherence import ROOT, source
from reference import Fat12
from boot import boot
from mkvol import blank
from voldata import Volume


def main():
    candidate=pathlib.Path(sys.argv[1]).resolve();rows=[];lba=2878
    with tempfile.TemporaryDirectory(prefix='gpldos-cache-volumes-') as tmp:
        tmp=pathlib.Path(tmp)
        for write in [False,True]:
            assembly=source(True,write,'none').replace('mov ax,1\nmov bx,offset sector_buffer','mov ax,0\nmov bx,offset sector_buffer').replace('mov dx,33\n',f'mov dx,{lba}\n')
            (tmp/'p.s').write_text(assembly)
            subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
            for native in [False,True]:
                media=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=media.read_bytes();disk=Fat12(original)
                for name,data in [('COHER.COM',(tmp/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCOHER.COM\r\n')]:disk.replace(name,data)
                if native:disk.replace('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes())
                # Require a free A: sector before introducing our raw marker.
                assert disk.get(lba-31)==0
                disk.data[lba*512:(lba+1)*512]=b'R'*512
                a=tmp/'a.img';a.write_bytes(disk.data)
                volume=Volume(blank((ROOT/'build/boot.bin').read_bytes()));volume.add_file('COHER.DAT',b'O'*512,first_cluster=lba-31)
                before=bytes(volume.data);b=tmp/'b.img';b.write_bytes(before)
                output=boot(a,b'A> ' if native else b'COHER DONE',[('coher',b'COHER DONE')] if native else (),floppy_writable=True,extra_image=b,extra_floppy_writable=True)
                stop=output.index(b'COHER DONE');words=struct.unpack('<17H',output[stop-34:stop]);after=b.read_bytes();final=Volume(after)
                for i in [2,5,8,10,13,15]:assert words[i]&1==0,(i,words)
                rawbyte=ord('N' if write else 'R');assert words[3]==words[16]==rawbyte and words[6]==words[11]==ord('X'),words
                assert final.read_file('COHER.DAT')==b'X'+b'O'*511
                masked=bytearray(after);masked[lba*512:(lba+1)*512]=before[lba*512:(lba+1)*512]
                entry=volume.lookup('COHER.DAT')['offset'];masked[entry+22:entry+26]=before[entry+22:entry+26]
                assert masked==before and media.read_bytes()==original
                expected=bytearray(disk.data);expected[lba*512:(lba+1)*512]=bytes([rawbyte])*512;assert a.read_bytes()==expected
                rows.append({'runtime':'GPLDOS' if native else 'PC DOS','raw_write':write,'words':list(words),'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()})
                print(rows[-1],flush=True)
    (candidate/'build/raw-cache-volumes.json').write_text(json.dumps({'rows':rows,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'scope':'Classic raw A: read/write versus dirty B: file at same LBA2878; exact A/B media changes checked'},indent=2)+'\n')


if __name__=='__main__':main()
