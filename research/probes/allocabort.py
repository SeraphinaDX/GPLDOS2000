# SPDX-License-Identifier: GPL-3.0-only
"""EXEC child Abort during eviction of dirty data before a new allocation."""
import pathlib
base=pathlib.Path(__file__).with_name('blockabort.py');source=base.read_text()
setup='''mov bx,word ptr [fault_handle]
mov cx,1
mov dx,offset faultbuffer
mov ah,0x40
int 0x21
jc failed
mov bx,word ptr [fault_handle]
xor cx,cx
mov dx,4096
mov ax,0x4200
int 0x21
jc failed
'''
needle="        child=assemble("
insertion="        body=body.replace('mov cx,1024','mov cx,1',1)\n        body=body.replace('mov ax,0x3513\\n',"+repr(setup)+"+'mov ax,0x3513\\n',1)\n"
assert source.count(needle)==1;source=source.replace(needle,insertion+needle,1)
source=source.replace("(b'BUFFERS=1\\r\\n' if args.metadata_read else b'')","b'BUFFERS=1\\r\\n'",1)
needle='            try:return ordinary(image,expected,commands,**kwargs)'
replacement='''            try:
                result=ordinary(image,expected,commands,**kwargs)
                data=Volume(image.read_bytes()).read_file('FAULT.DAT')
                targets['native' if native else 'reference'].update(file_size=len(data),file_sha256=hashlib.sha256(data).hexdigest(),changed_bytes=sum(b!=ord('Q') for b in data))
                return result'''
assert source.count(needle)==1;source=source.replace(needle,replacement,1).replace("'metadata_read':args.metadata_read","'allocation_eviction':True,'metadata_read':args.metadata_read",1)
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
