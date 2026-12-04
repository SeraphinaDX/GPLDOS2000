# SPDX-License-Identifier: GPL-3.0-only
"""Independent protected-media operations; each boots fresh read-only media."""
import pathlib,sys,tempfile,subprocess,json,hashlib
from protectedtimeline import ROOT,SOURCE,boot,Fat12,Volume,seed_directory
OPEN='mov dx,offset lock\nmov ax,0x3d02\nint 0x21\nmov word ptr [handle],ax\ncall record\n'
OPS={
'overwrite': 'mov bx,word ptr [handle]\nmov dx,offset payload\nmov cx,1\nmov ah,0x40\nint 0x21\n',
'settime':'mov bx,word ptr [handle]\nmov cx,0x645c\nmov dx,0x5822\nmov ax,0x5701\nint 0x21\n',
 'truncate':'mov bx,word ptr [handle]\nxor cx,cx\nmov ah,0x40\nint 0x21\n',
'create':'mov dx,offset fresh\nxor cx,cx\nmov ah,0x3c\nint 0x21\n',
'mkdir':'mov dx,offset folder\nmov ah,0x39\nint 0x21\n',
'rename':'mov dx,offset lock\nmov di,offset fresh\npush cs\npop es\nmov ax,0x5600\nint 0x21\n',
'rmdir':'mov dx,offset empty\nmov ah,0x3a\nint 0x21\n',
'delete':'mov dx,offset lock\nmov ah,0x41\nint 0x21\n',
'setattr':'mov dx,offset lock\nmov cx,1\nmov ax,0x4301\nint 0x21\n'}
def main():
 records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-protected-fresh-') as t:
  tmp=pathlib.Path(t)
  for name,op in OPS.items():
   needs_open=name in ('overwrite','settime','truncate')
   code=SOURCE[:SOURCE.index('mov dx,offset lock')]+(OPEN if needs_open else '')+op+'call record\n'+('mov bx,word ptr [handle]\nmov ah,0x3e\nint 0x21\n' if needs_open else '')+SOURCE[SOURCE.index('push ds\nlds dx'):]
   (tmp/'p.s').write_text(code);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
   probe=(tmp/'p.com').read_bytes()
   for native in (False,True):
    src=pathlib.Path('/tmp/gpldos-staletime-testroot/build/gpldos.img') if native else ROOT/'images/pcdos2000/disk01.img'
    original=src.read_bytes();disk=Fat12(original);disk.replace('PTIME.COM',probe);disk.replace('LOCK.DAT',b'protected payload');disk.replace('CONFIG.SYS',b'FILES=64\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPTIME\r\n')
    v=Volume(disk.data);seed_directory(v);image=tmp/'disk.img';image.write_bytes(v.data)
    output=boot(image,b'A> ' if native else b'PTIME DONE',[('ptime',b'PTIME DONE')] if native else ())
    assert image.read_bytes()==v.data and src.read_bytes()==original
    lines=[line for line in output.splitlines() if len(line)==32 and all(c in b'0123456789ABCDEF' for c in line)]
    assert len(lines)==(2 if needs_open else 1),(name,native,output)
    line=lines[-1];row=dict(zip(['ax','carry','calls','critical_ax','critical_di','extended_ax','extended_bx','extended_cx'],[int(line[i:i+4],16) for i in range(0,32,4)]))
    records.append(dict(operation=name,native=native,source_sha256=hashlib.sha256(original).hexdigest(),probe_sha256=hashlib.sha256(probe).hexdigest(),result=row));print(json.dumps(records[-1]),flush=True)
    (ROOT/'build/protected-fresh-results.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
