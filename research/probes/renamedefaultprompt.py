# SPDX-License-Identifier: GPL-3.0-only
"""Default protected-B rename UI, using actual emulated keyboard choices."""
import argparse,hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
for name in ['tests','tools','research/probes']:sys.path.insert(0,str(ROOT/name))
from cacheprotectedmeta import assembly
from driverdefaultoracle import interactive_boot
from reference import Fat12
from voldata import Volume
from mkvol import blank

def main():
 p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);a=p.parse_args();rows=[]
 with tempfile.TemporaryDirectory(prefix='rename-default-ui-') as tmp:
  work=Path(tmp)
  for fcb in [False,True]:
   for choices in ['F','RF','XF','IF']:
    code=assembly('rename').replace('mov dx,offset critical\nmov ax,0x2524\nint 0x21\n','',1)
    if fcb:
     code=code.replace('mov dx,offset filename\nmov di,offset fresh\nmov ah,0x56',
                       'mov dx,offset rename_fcb\nmov ah,0x17')
     code+='\nrename_fcb: .byte 2\n.ascii "LOCK    DAT"\n.space 5\n.ascii "NEW     DAT"\n.space 9\n'
    code=code.replace('mov si,offset record\nmov cx,12',
       'mov ax,0x5900\nxor bx,bx\nint 0x21\nmov word ptr [record+12],ax\nmov si,offset record\nmov cx,14').replace('record: .space 12','record: .space 14')
    (work/'p.s').write_text(code)
    subprocess.run(['as','--32','-o',str(work/'p.o'),str(work/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'p.com'),str(work/'p.o')],check=True)
    for native in [False,True]:
     source=a.package/'gpldos-boot.img' if native else ROOT/'images/pcdos2000/disk01.img'
     original=source.read_bytes();disk=Fat12(original)
     for name,data in [('PMETA.COM',(work/'p.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')]:disk.replace(name,data)
     image=work/'a.img';image.write_bytes(disk.data)
     v=Volume(blank((a.package/'boot.bin').read_bytes()));v.add_file('LOCK.DAT',b'O'*512,first_cluster=2)
     protected=bytes(v.data);second=work/'b.img';second.write_bytes(protected)
     try:
      output,screens,queues=interactive_boot(image,b'META DONE',choices,mask=0x1d,
         extra_image=second,floppy_writable=False,prompt_text='Abort, Retry, Fail?',capture_final=True)
     except Exception as error:
      a.output.write_text(json.dumps(dict(status='probe failed',rows=rows,api='FCB17' if fcb else 'AH56',
          choices=choices,runtime='GPL-DOS' if native else 'PC DOS',failure=repr(error)),indent=2)+'\n')
      raise
     stop=output.index(b'META DONE');words=list(struct.unpack('<7H',output[stop-14:stop]))
     assert image.read_bytes()==disk.data and second.read_bytes()==protected and source.read_bytes()==original
     rows.append(dict(runtime='GPL-DOS' if native else 'PC DOS',api='FCB17' if fcb else 'AH56',
       choices=choices,words=words,screens=screens,keyboard_queues=queues,
       probe_sha256=hashlib.sha256((work/'p.com').read_bytes()).hexdigest(),source_sha256=hashlib.sha256(original).hexdigest()))
     print(rows[-1]['runtime'],rows[-1]['api'],choices,words,flush=True)
     a.output.write_text(json.dumps(dict(status='observed',rows=rows,
       limitations=['Default B: write-protect UI only; no Abort or localized/other errors',
                    'Callback-count fields zero because no custom INT24 handler installed']),indent=2)+'\n')
if __name__=='__main__':main()
