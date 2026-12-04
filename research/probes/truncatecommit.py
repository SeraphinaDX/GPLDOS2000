# SPDX-License-Identifier: GPL-3.0-only
"""Deferred zero truncation followed by explicit commit and final close."""
import pathlib
base=pathlib.Path(__file__).with_name('truncatefault.py');s=base.read_text()
extra='''
old="close=close.replace(ending,'mov byte ptr [fault_enabled],1\\\\n'+ending,1)"
new="close=close.replace(ending,'mov byte ptr [fault_enabled],1\\\\nmov bx,word ptr [fault_handle]\\\\nmov ah,0x68\\\\nint 0x21\\\\n',1)"
assert s.count(old)==1;s=s.replace(old,new,1)
'''
s=s.replace("exec(compile(s,str(base),'exec')",extra+"\nexec(compile(s,str(base),'exec')",1)
s=s.replace("'operation':'AH40 CX0 truncate at position0'","'operation':'AH40 CX0 truncate then AH68 commit; close_result is commit and reclose_result is final close'",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
