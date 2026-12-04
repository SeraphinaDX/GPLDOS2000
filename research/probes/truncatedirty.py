# SPDX-License-Identifier: GPL-3.0-only
"""Cached-byte write followed by zero truncation and close fault capture."""
import pathlib
base=pathlib.Path(__file__).with_name('blockcritical.py');root=base.parents[2]
s=base.read_text().replace('assert 528<=args.count<=4096','assert 1<=args.count<=4096',1)
s=s.replace('mov cx,0x645c\\nmov dx,0x5822\\nmov ax,0x5701\\nint 0x21','xor cx,cx\\nmov ah,0x40\\nint 0x21',1)
lookup=(root/'tests/programs/sfttest.s').read_text().split('record:\n',1)[1].split('fail:\n',1)[0].replace('record_','truncate_sft_').replace('[index]','[truncate_index]').replace('[stride]','[truncate_stride]')
addition='\ntruncate_sft:\n'+lookup+'\ntruncate_index: .word 0\ntruncate_stride: .word 53\ntruncate_callback_sft: .long 0\n'
init='''mov ah,0x30
int 0x21
cmp al,4
jb truncate_callback_stride
mov word ptr [truncate_stride],59
truncate_callback_stride:
mov bx,word ptr [fault_handle]
call truncate_sft
jc failed
mov word ptr [truncate_callback_sft],di
mov word ptr [truncate_callback_sft+2],es
'''
s=s.replace('mov ax,0x3513\n',init+'mov bx,word ptr [fault_handle]\nmov cx,1\nmov dx,offset faultbuffer\nmov ah,0x40\nint 0x21\njc failed\nmov bx,word ptr [fault_handle]\nxor cx,cx\nxor dx,dx\nmov ax,0x4200\nint 0x21\njc failed\n'+'mov ax,0x3513\n',1)
callback='''fault24:
push eax
push es
push bx
les bx,dword ptr cs:[truncate_callback_sft]
mov ax,word ptr es:[bx+11]
mov word ptr cs:[results+160],ax
mov eax,dword ptr es:[bx+17]
mov dword ptr cs:[results+164],eax
pop bx
pop es
pop eax
push bx
mov bx,word ptr cs:[results+12]
cmp bx,8
jae truncate_log_done
shl bx,2
mov word ptr cs:[results+112+bx],ax
mov word ptr cs:[results+114+bx],di
truncate_log_done:
pop bx
'''
assignment="TAIL=TAIL.replace('fault24:\\n',"+repr(callback)+",1)+"+repr(addition)
s=s.replace("if __name__=='__main__':",assignment+"\nif __name__=='__main__':",1)
snapshot='''pusha
push es
mov bx,word ptr [fault_handle]
call truncate_sft
jc failed
mov ax,word ptr es:[di+11]
mov word ptr [results+148],ax
mov eax,dword ptr es:[di+17]
mov dword ptr [results+152],eax
pop es
popa
'''
s=s.replace('mov word ptr [results+8],cx\n','mov word ptr [results+8],cx\n'+snapshot,1)
s=s.replace("'api_ax':driverload.word(r,0)","'critical_log':[[driverload.word(r,112+i*4),driverload.word(r,114+i*4)] for i in range(min(driverload.word(r,12),8))],'cached_cluster':driverload.word(r,148),'cached_size':int.from_bytes(r[152:156],'little'),'callback_cached_cluster':driverload.word(r,160),'callback_cached_size':int.from_bytes(r[164:168],'little'),'api_ax':driverload.word(r,0)",1)
s=s.replace('data=Volume(image.read_bytes()).read_file(file_path)',"try:data=Volume(image.read_bytes()).read_file(file_path);read_error=None\n   except AssertionError:data=b'';read_error='invalid chain or short allocation'",1)
s=s.replace("'size':len(data),'changed_bytes'","'read_error':read_error,'directory_size':Volume(image.read_bytes()).lookup(file_path)['size'],'size':len(data),'changed_bytes'",1)
s=s.replace("'scenario']={**vars(args)","'scenario']={'operation':'cached byte write then AH40 CX0 truncate at position0',**vars(args)",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
