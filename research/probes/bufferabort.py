# SPDX-License-Identifier: GPL-3.0-only
"""Buffered-data flush Abort lifecycle, observed from an EXEC parent."""
import pathlib,sys
reset='--reset' in sys.argv
commit='--commit' in sys.argv
if commit:sys.argv.remove('--commit')
assert not (reset and commit)
if reset:sys.argv.remove('--reset')
base=pathlib.Path(__file__).with_name('blockabort.py');source=base.read_text()
needle='        child=assemble('
insertion="""        body=body.replace('mov cx,1024','mov cx,1',1)
        ending='mov bx,word ptr [fault_handle]\\nmov ah,0x3e\\nint 0x21\\n'
        assert body.endswith(ending)
        body=body[:-len(ending)]
        flush="""+repr('mov bx,word ptr [fault_handle]\nmov ah,0x68\nint 0x21\n' if commit else 'mov ah,0x0d\nint 0x21\n' if reset else 'mov bx,word ptr [fault_handle]\nmov ah,0x3e\nint 0x21\n')+"""
        body=body.replace('push ds\\nlds dx,dword ptr [old13]','mov byte ptr [flush_armed],1\\n'+flush+'push ds\\nlds dx,dword ptr [old13]',1)
        tail=tail.replace('fault13:\\n','fault13:\\ncmp byte ptr cs:[flush_armed],0\\nje chain13\\n',1)+'\\nflush_armed: .byte 0\\n'
"""
assert source.count(needle)==1;source=source.replace(needle,insertion+needle)
source=source.replace("'metadata_read':args.metadata_read","'buffer_flush':"+repr('commit' if commit else 'reset' if reset else 'close')+",'metadata_read':args.metadata_read",1)
old='            try:return ordinary(image,expected,commands,**kwargs)'
new="""            try:
                output=ordinary(image,expected,commands,**kwargs)
                data=Volume(image.read_bytes()).read_file('FAULT.DAT')
                targets['native' if native else 'reference'].update(file_sha256=hashlib.sha256(data).hexdigest(),changed_bytes=sum(b!=ord('Q') for b in data),prefix=data[:16].hex())
                return output"""
assert source.count(old)==1;source=source.replace(old,new,1)
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
