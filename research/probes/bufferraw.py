# SPDX-License-Identifier: GPL-3.0-only
"""Direct block-driver read after a cached partial file write."""
import pathlib
base=pathlib.Path(__file__).with_name('blockcritical.py');s=base.read_text().replace('assert 528<=args.count<=4096','assert 1<=args.count<=4096',1)
setup='''mov ah,0x30
int 0x21
cmp al,4
jb raw_version_ready
mov byte ptr [raw_dpb_offset],19
raw_version_ready:
mov dl,1
mov ah,0x32
int 0x21
mov ax,ds
mov es,ax
push cs
pop ds
mov al,byte ptr es:[bx+1]
mov byte ptr [raw_packet+1],al
movzx ax,byte ptr [raw_dpb_offset]
add bx,ax
les di,dword ptr es:[bx]
mov ax,es
mov word ptr [raw_strategy+2],ax
mov word ptr [raw_interrupt+2],ax
mov ax,word ptr es:[di+6]
mov word ptr [raw_strategy],ax
mov ax,word ptr es:[di+8]
mov word ptr [raw_interrupt],ax
'''
s=s.replace('mov ax,0x3513\n',setup+'mov ax,0x3513\n',1)
read='''push cs
pop es
mov ax,cs
mov word ptr [raw_packet+16],ax
mov word ptr [raw_packet+14],offset raw_buffer
mov ax,word ptr [raw_sector]
mov word ptr [raw_packet+20],ax
mov bx,offset raw_packet
lcall [raw_strategy]
lcall [raw_interrupt]
mov ax,word ptr [raw_packet+3]
mov word ptr [results+90],ax
mov si,offset raw_buffer
mov di,offset results+96
mov cx,16
rep movsb
'''
needle='push cs\npop es\nmov si,offset faultbuffer\nmov di,offset results+24';assert s.count(needle)==1;s=s.replace(needle,read+needle,1)
extra='''
raw_dpb_offset: .byte 18
raw_strategy: .long 0
raw_interrupt: .long 0
raw_marker: .ascii "GLRAW??"
raw_sector: .word 0x6655
raw_packet: .byte 26,0,4
.space 11
.word 0,0,1,0
.space 4
raw_buffer: .space 512
'''
s=s.replace("tail=TAIL.replace(","tail=(TAIL+"+repr(extra)+").replace(",1)
needle="app=app.replace(marker,b'GLFAULT!'+bytes([cylinder,head,sector+1]))";assert s.count(needle)==1
s=s.replace(needle,needle+"\n   raw_marker=b'GLRAW??'+bytes([0x55,0x66]);assert app.count(raw_marker)==1\n   app=app.replace(raw_marker,b'GLRAW??'+lba.to_bytes(2,'little'))",1)
s=s.replace("'api_ax':driverload.word(r,0)","'raw_status':driverload.word(r,90),'raw_prefix':r[96:112].hex(),'api_ax':driverload.word(r,0)",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
