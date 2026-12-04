# SPDX-License-Identifier: GPL-3.0-only
"""Debug-port BIOS write-order evidence for the original creation fault probe."""
import pathlib
base=pathlib.Path(__file__).with_name('createfault.py');wrapper=base.read_text()
trace='''fault13:
pushf
cmp ah,3
jne trace_skip
pusha
mov bp,sp
mov al,'W'
out 0xe9,al
mov dx,word ptr ss:[bp+14]
call write_trace_hex
mov dx,word ptr ss:[bp+12]
call write_trace_hex
mov dx,word ptr ss:[bp+10]
call write_trace_hex
mov al,10
out 0xe9,al
popa
trace_skip:
popf
'''
helper='''
write_trace_hex:
mov cx,4
write_trace_digit:
rol dx,4
mov al,dl
and al,15
add al,'0'
cmp al,'9'
jbe write_trace_output
add al,7
write_trace_output:
out 0xe9,al
loop write_trace_digit
ret
'''
# Add write-entry logging and save the captured debug output.
assignment="TAIL=TAIL.replace('fault13:\\n',"+repr(trace)+").replace('fault24:\\n','fault24:\\npush ax\\nmov al,69\\nout 0xe9,al\\npop ax\\n')+"+repr(helper)
# literal backslash-n above must evaluate as newline in the generated Python.
extra='source=source.replace("if __name__==\'__main__\':",'+repr(assignment+'\nif __name__==\'__main__\':')+',1)\n'
extra+="source=source.replace('output=ordinary(image,expected,commands,**kwargs)',\"output=ordinary(image,expected,commands,**kwargs)\\n   pathlib.Path('/run/media/britney/fedora/DOS/build/create-write-trace-'+('native' if native else 'reference')+'.log').write_bytes(output)\")\n"
needle="exec(compile(source,str(base),'exec'),"
assert wrapper.count(needle)==1
wrapper=wrapper.replace(needle,extra+needle)
exec(compile(wrapper,str(base),'exec'),{'__name__':'__main__','__file__':str(base),'trace':trace,'helper':helper})
