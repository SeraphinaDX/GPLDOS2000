# SPDX-License-Identifier: GPL-3.0-only
"""Read a dirty partial write before close while data-write faults remain armed."""
import pathlib
base=pathlib.Path(__file__).with_name('blockcritical.py');source=base.read_text().replace('assert 528<=args.count<=4096','assert 1<=args.count<=4096',1)
needle='push cs\npop es\nmov si,offset faultbuffer\nmov di,offset results+24'
readback='''mov bx,word ptr [fault_handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
mov bx,word ptr [fault_handle]
mov dx,offset faultbuffer
mov cx,0x0400
mov ah,0x3f
int 0x21
mov word ptr [results+90],ax
pushf
pop ax
and ax,1
mov word ptr [results+92],ax
'''
assert source.count(needle)==1;source=source.replace(needle,readback+needle,1)
source=source.replace("'api_ax':driverload.word(r,0)","'readback_ax':driverload.word(r,90),'readback_cf':driverload.word(r,92),'api_ax':driverload.word(r,0)",1)
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
