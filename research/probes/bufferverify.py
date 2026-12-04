# SPDX-License-Identifier: GPL-3.0-only
"""GPLDOS-specific VERIFY readback after a cached write and VERIFY transition."""
import pathlib,sys,tempfile,json
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
import boot
boot.ROOT=pathlib.Path(sys.argv[1])
base=pathlib.Path(__file__).with_name('verifycritical.py');source=base.read_text().replace('assert code==5 and','assert code==6 and',1).replace('assert code==512 and not flags&1 and count==0 and calls==0','assert not flags&1 and count==0 and calls==0',1)
ns={'__name__':'bufferverify_probe','__file__':str(base)};exec(compile(source,str(base),'exec'),ns)
a=ns['ASM'];a=a.replace('mov ax,0x2e01','''mov bx,word ptr [handle]
mov dx,offset payload
mov cx,1
mov ah,0x40
int 0x21
jc failed
mov ax,0x2e01''',1)
a=a.replace('mov bx,word ptr [handle]\nmov dx,offset payload\nmov cx,512\nmov ah,0x40\nint 0x21','mov bx,word ptr [handle]\nmov ah,0x3e\nint 0x21',1)
a=a.replace('mov bx,word ptr [handle]\nxor cx,cx\nxor dx,dx','''mov dx,offset target
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
mov bx,ax
xor cx,cx
xor dx,dx''',1)
a=a.replace('# Restore BIOS vector before any later disk access.','mov bx,word ptr [handle]\nmov ah,0x3e\nint 0x21\njnc failed\ncmp ax,6\njne failed\n# Restore BIOS vector before any later disk access.',1)
ns['ASM']=a
with tempfile.TemporaryDirectory(prefix='gpldos-bufferverify-') as t:
 rows=[ns['run'](mode,pathlib.Path(t)) for mode in ('read-error','mismatch','disabled')]
(boot.ROOT/'build/bufferverify-results.json').write_text(json.dumps(rows,indent=2)+'\n')
print('PASS: cached write VERIFY transition, physical read faults/mismatch, close release and recovery')
