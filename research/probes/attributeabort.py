# SPDX-License-Identifier: GPL-3.0-only
"""Attribute-write Abort observed from an EXEC parent."""
import pathlib
base=pathlib.Path(__file__).with_name('blockabort.py');source=base.read_text()
needle='        if args.metadata:\n            mark=lambda'
insertion="        body=body.replace('mov dx,offset faultbuffer\\nmov cx,1024\\nmov ah,0x40\\nint 0x21','mov dx,offset faultname\\nmov cx,1\\nmov ax,0x4301\\nint 0x21',1)\n"
assert source.count(needle)==1;source=source.replace(needle,insertion+needle)
source=source.replace("fault_enabled: .byte 0","fault_enabled: .byte 1")
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
