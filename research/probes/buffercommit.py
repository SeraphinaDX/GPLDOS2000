# SPDX-License-Identifier: GPL-3.0-only
"""Explicit file commit with a buffered partial overwrite and targeted fault."""
import pathlib
base=pathlib.Path(__file__).with_name('blockcritical.py');s=base.read_text().replace('assert 528<=args.count<=4096','assert 1<=args.count<=4096',1)
old="close=close.replace(ending,'mov byte ptr [fault_enabled],1\\n'+ending,1)"
new="close=close.replace(ending,'mov byte ptr [fault_enabled],1\\nmov bx,word ptr [fault_handle]\\nmov ah,0x68\\nint 0x21\\n',1)"
assert s.count(old)==1;s=s.replace(old,new,1).replace("'scenario']={**vars(args)","'scenario']={'flush_operation':'AH68 file commit',**vars(args)",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
