# SPDX-License-Identifier: GPL-3.0-only
"""Edit an open file's root entry through its block driver, then close it."""
import pathlib,sys
short='--short-entry' in sys.argv
if short:sys.argv.remove('--short-entry')
mode='clean' if '--clean' in sys.argv else 'timestamp' if '--set-time' in sys.argv else 'data'
for flag in ['--clean','--set-time']:
 if flag in sys.argv:sys.argv.remove(flag)
base=pathlib.Path(__file__).with_name('bufferraw.py');wrapper=base.read_text()
needle="needle='push cs\\npop es\\nmov si,offset faultbuffer";pos=wrapper.index(needle)
edit='''mov bx,word ptr [raw_entry_offset]
mov ax,word ptr [raw_alternate_cluster]
mov word ptr [raw_buffer+bx+26],ax
mov byte ptr [raw_packet+2],8
mov word ptr [raw_packet+3],0
mov bx,offset raw_packet
lcall [raw_strategy]
lcall [raw_interrupt]
mov ax,word ptr [raw_packet+3]
mov word ptr [results+94],ax
'''
if short:edit=edit.replace('mov word ptr [raw_buffer+bx+26],ax','mov word ptr [raw_buffer+bx+26],ax\nmov dword ptr [raw_buffer+bx+28],512',1)
wrapper=wrapper[:pos]+'read+='+repr(edit)+'\n'+wrapper[pos:]
wrapper=wrapper.replace('raw_buffer: .space 512','raw_edit_marker: .ascii "GLALT??"\nraw_entry_offset: .word 0x7755\nraw_alternate_cluster: .word 0x8866\nraw_buffer: .space 512',1)
needle="exec(compile(s,str(base),'exec'),"
insertion="s=s.replace(\"[('FAULT.DAT',b'Q'*4096)]\",\"[('FAULT.DAT',b'Q'*4096),('ALT.DAT',b'R'*4096)]\",1)\n"
insertion+="s=s.replace(\"b'GLRAW??'+lba.to_bytes(2,'little')\",\"b'GLRAW??'+(entry['offset']//v.bps).to_bytes(2,'little')\",1)\n"
patch="   alt=v.lookup('ALT.DAT')['cluster']\n   edit_marker=b'GLALT??'+bytes([0x55,0x77,0x66,0x88]);assert app.count(edit_marker)==1\n   app=app.replace(edit_marker,b'GLALT??'+(entry['offset']%v.bps).to_bytes(2,'little')+alt.to_bytes(2,'little'))\n"
insertion+='s=s.replace("   disk=Fat12(image.read_bytes());disk.replace(\'DPROBE.COM\',app)",'+repr(patch+"   disk=Fat12(image.read_bytes());disk.replace('DPROBE.COM',app)")+',1)\n'
insertion+="s=s.replace(\"'raw_status':driverload.word(r,90)\",\"'raw_write_status':driverload.word(r,94),'raw_status':driverload.word(r,90)\",1)\n"
insertion+="s=s.replace(\"'size':len(data),'changed_bytes'\",\"'size':len(data),'entry_is_original':Volume(image.read_bytes()).lookup(file_path)['cluster']==entry['cluster'],'entry_is_alternate':Volume(image.read_bytes()).lookup(file_path)['cluster']==alt,'changed_bytes'\",1)\n"
if mode!='data':
 operation='xor ax,ax\nclc' if mode=='clean' else 'mov cx,0x645c\nmov dx,0x5822\nmov ax,0x5701\nint 0x21'
 change="  body=body.replace(f'mov dx,offset faultbuffer\\nmov cx,{args.count}\\nmov ah,0x40\\nint 0x21',"+repr(operation)+",1)\n"
 insertion+='s=s.replace("  if args.timestamp_set:body=",'+repr(change+'  if args.timestamp_set:body=')+',1)\n'
assert wrapper.count(needle)==1;wrapper=wrapper.replace(needle,insertion+needle)
exec(compile(wrapper,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
