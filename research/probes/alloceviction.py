# SPDX-License-Identifier: GPL-3.0-only
"""Dirty existing sector followed by one-byte allocation under write faults."""
import pathlib
base=pathlib.Path(__file__).with_name('blockcritical.py');s=base.read_text().replace('assert 528<=args.count<=4096','assert 1<=args.count<=4096',1)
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
s=s.replace('mov ax,0x3513\n',setup+'mov ax,0x3513\n',1)
log='''fault24:
push bx
mov bx,word ptr cs:[results+12]
cmp bx,8
jae allocation_log_done
shl bx,2
mov word ptr cs:[results+112+bx],ax
mov word ptr cs:[results+114+bx],di
allocation_log_done:
pop bx
'''
observer='fault13:\npushf\ncmp ah,3\njne allocation_observe_done\ninc word ptr cs:[results+188]\nallocation_observe_done:\npopf\n'
assignment="TAIL=TAIL.replace('fault13:\\n',"+repr(observer)+",1)\nTAIL=TAIL.replace('fault24:\\n',"+repr(log)+",1)"
s=s.replace("if __name__=='__main__':",assignment+"\nif __name__=='__main__':",1)
s=s.replace('mov word ptr [results+8],cx\n','mov word ptr [results+8],cx\nmov ax,word ptr [results+12]\nmov word ptr [results+184],ax\nmov ax,word ptr [results+188]\nmov word ptr [results+186],ax\n',1)
s=s.replace("'api_ax':driverload.word(r,0)","'callbacks_at_api':driverload.word(r,184),'write_requests_at_api':driverload.word(r,186),'critical_log':[[driverload.word(r,112+i*4),driverload.word(r,114+i*4)] for i in range(min(driverload.word(r,12),8))],'api_ax':driverload.word(r,0)",1)
s=s.replace("'scenario']={**vars(args)","'scenario']={'operation':'buffer byte at0 then write count at4096; offset option must remain0',**vars(args)",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
