# SPDX-License-Identifier: GPL-3.0-only
"""Observe AH0D disk reset while a partial data overwrite is buffered."""
import pathlib,sys
carry='--set-carry' in sys.argv
if carry:sys.argv.remove('--set-carry')
base=pathlib.Path(__file__).with_name('blockcritical.py');s=base.read_text().replace('assert 528<=args.count<=4096','assert 1<=args.count<=4096',1)
old="close=close.replace(ending,'mov byte ptr [fault_enabled],1\\n'+ending,1)"
new="close=close.replace(ending,'mov byte ptr [fault_enabled],1\\nmov ah,0x0d\\nint 0x21\\n',1)"
new=new.replace('mov ah,0x0d\\nint 0x21','mov ah,0x0d\\n'+('stc' if carry else 'clc')+'\\nint 0x21')
assert s.count(old)==1;s=s.replace(old,new,1).replace("'scenario']={**vars(args)","'scenario']={'flush_operation':'AH0D disk reset',**vars(args)",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
