# SPDX-License-Identifier: GPL-3.0-only
"""Native handle/FCB rename on protected B:, with Fail and Retry/Fail."""
import argparse,hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
for directory in ['tests','tools','research/probes']:sys.path.insert(0,str(ROOT/directory))
from cacheprotectedmeta import assembly
from boot import boot
from reference import Fat12
from mkvol import blank
from voldata import Volume

def main():
 p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);p.add_argument('--prime',action='store_true');a=p.parse_args();rows=[]
 with tempfile.TemporaryDirectory(prefix='rename-protected-') as tmp:
  work=Path(tmp)
  for fcb in [False,True]:
   for retry in [False,True]:
    code=assembly('rename')
    if a.prime:
     code=code.replace('cld\n','cld\nmov dx,offset filename\nmov ax,0x4300\nint 0x21\n',1)
    if fcb:
     code=code.replace('mov dx,offset filename\nmov di,offset fresh\nmov ah,0x56',
                       'mov dx,offset rename_fcb\nmov ah,0x17')
     code+='\nrename_fcb: .byte 2\n.ascii "LOCK    DAT"\n.space 5\n.ascii "NEW     DAT"\n.space 9\n'
    code=code.replace('mov si,offset record\nmov cx,12',
        'mov ax,0x5900\nxor bx,bx\nint 0x21\nmov word ptr [record+12],ax\nmov si,offset record\nmov cx,14')
    code=code.replace('record: .space 12','record: .space 14')
    critical='''pusha
mov word ptr cs:[critical_regs],ax
mov word ptr cs:[critical_regs+2],di
mov si,offset critical_marker
mov cx,9
critical_emit:
mov al,byte ptr cs:[si]
out 0xe9,al
inc si
loop critical_emit
popa
'''
    code=code.replace('critical:\n','critical:\n'+critical)
    if retry:code=code.replace('inc word ptr cs:[calls]\nmov al,3',
       'inc word ptr cs:[calls]\ncmp word ptr cs:[calls],1\njne fail_choice\nmov al,1\niret\nfail_choice:\nmov al,3')
    code+='\ncritical_marker: .ascii "CRIT!"\ncritical_regs: .space 4\n'
    (work/'p.s').write_text(code)
    subprocess.run(['as','--32','-o',str(work/'p.o'),str(work/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'p.com'),str(work/'p.o')],check=True)
    for native in [False,True]:
     source=a.package/'gpldos-boot.img' if native else ROOT/'images/pcdos2000/disk01.img'
     original=source.read_bytes();disk=Fat12(original)
     disk.replace('PMETA.COM',(work/'p.com').read_bytes())
     disk.replace('CONFIG.SYS',b'BUFFERS=15\r\nFILES=40\r\n')
     disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPMETA.COM\r\n')
     image=work/'a.img';image.write_bytes(disk.data)
     volume=Volume(blank((a.package/'boot.bin').read_bytes()))
     volume.add_file('LOCK.DAT',b'O'*512,first_cluster=2)
     protected=bytes(volume.data);second=work/'b.img';second.write_bytes(protected)
     log=boot(image,b'META DONE',extra_image=second)
     stop=log.index(b'META DONE');words=list(struct.unpack('<7H',log[stop-14:stop]))
     callbacks=[];cursor=0
     while (cursor:=log.find(b'CRIT!',cursor))>=0:
      callbacks.append(list(struct.unpack('<2H',log[cursor+5:cursor+9])));cursor+=9
     assert second.read_bytes()==protected and image.read_bytes()==disk.data
     assert source.read_bytes()==original
     rows.append(dict(runtime='GPL-DOS' if native else 'PC DOS',api='FCB17' if fcb else 'AH56',
       retry=retry,primed=a.prime,words=words,critical_ax_di=callbacks,
       source_sha256=hashlib.sha256(original).hexdigest(),
       probe_sha256=hashlib.sha256((work/'p.com').read_bytes()).hexdigest()))
     print(rows[-1],flush=True)
     a.output.write_text(json.dumps(dict(status='observed',rows=rows,
       layout='operation AX/FLAGS/callback count, close AX/FLAGS/total callbacks, extended error',
       limitations=['Readonly B: only; Fail or one Retry then Fail; stops before process cleanup',
                    'Raw undefined register/flag fields retained; interpret per API']),indent=2)+'\n')
if __name__=='__main__':main()
