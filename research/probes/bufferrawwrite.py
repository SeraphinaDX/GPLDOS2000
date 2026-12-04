# SPDX-License-Identifier: GPL-3.0-only
"""Raw sector write/read and ordinary file read with a dirty partial buffer."""
import pathlib,sys
verify='--verify-raw' in sys.argv
if verify:sys.argv.remove('--verify-raw')
base=pathlib.Path(__file__).with_name('bufferraw.py');wrapper=base.read_text()
needle="needle='push cs\\npop es\\nmov si,offset faultbuffer"
a=wrapper.index(needle)
request='''mov bx,offset raw_packet
lcall [raw_strategy]
lcall [raw_interrupt]
'''
write=request+'''mov ax,word ptr [raw_packet+3]
mov word ptr [results+94],ax
mov byte ptr [raw_packet+2],4
mov word ptr [raw_packet+3],0
'''
# Existing setup prepares pointers/LBA; issue write before the existing read.
insertion="read=read.replace('push cs\\npop es',"+repr('mov byte ptr [raw_faults_disabled],1\npush cs\npop es\nmov di,offset raw_buffer\nmov cx,512\nmov al,0x52\nrep stosb\nmov byte ptr [raw_packet+2],8\npush cs\npop es')+",1)\n"
insertion+="read=read.replace("+repr(request)+","+repr(write+request)+",1)\n"
file_read='''mov bx,word ptr [fault_handle]
xor cx,cx
xor dx,dx
mov ax,0x4200
int 0x21
mov bx,word ptr [fault_handle]
mov dx,offset raw_buffer
mov cx,16
mov ah,0x3f
int 0x21
mov word ptr [results+128],ax
push cs
pop es
mov si,offset raw_buffer
mov di,offset results+112
mov cx,16
rep movsb
'''
insertion+='read+='+repr(file_read)+'\n'
wrapper=wrapper[:a]+insertion+wrapper[a:]
if verify:wrapper=wrapper.replace('mov byte ptr [raw_packet+2],8','mov byte ptr [raw_packet+2],9')
needle="exec(compile(s,str(base),'exec'),"
insertion="s=s.replace(\"tail=(TAIL+\",\"tail=(TAIL.replace('fault13:\\\\n','fault13:\\\\ncmp byte ptr cs:[raw_faults_disabled],0\\\\njne chain13\\\\n')+\",1)\n"
insertion+="s=s.replace(\"'raw_status':driverload.word(r,90)\",\"'raw_write_status':driverload.word(r,94),'file_prefix':r[112:128].hex(),'file_read_count':driverload.word(r,128),'raw_status':driverload.word(r,90)\",1)\n"
wrapper=wrapper.replace('raw_buffer: .space 512','raw_faults_disabled: .byte 0\nraw_buffer: .space 512',1)
assert wrapper.count(needle)==1;wrapper=wrapper.replace(needle,insertion+needle,1)
exec(compile(wrapper,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
