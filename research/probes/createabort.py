# SPDX-License-Identifier: GPL-3.0-only
"""New-file directory write Abort observed from an EXEC parent."""
import pathlib
base=pathlib.Path(__file__).with_name('blockabort.py');source=base.read_text()
needle='        child=assemble('
insertion="        body=body.replace('mov dx,offset faultbuffer\\nmov cx,1024\\nmov ah,0x40\\nint 0x21','mov dx,offset createname\\nxor cx,cx\\nmov ah,0x3c\\nint 0x21',1)\n        tail+='\\ncreatename: .asciz \\\"CRFAULT.DAT\\\"\\n'\n"
assert source.count(needle)==1;source=source.replace(needle,insertion+needle)
source=source.replace('fault_enabled: .byte 0','fault_enabled: .byte 1')
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
