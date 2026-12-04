# SPDX-License-Identifier: GPL-3.0-only
"""Zero truncate followed by AH0D, recording reset state before final close."""
import pathlib,sys
carry="--set-carry" in sys.argv
if carry:sys.argv.remove("--set-carry")
base=pathlib.Path(__file__).with_name('truncatefault.py')
s=base.read_text()
extra='''
reset='mov ah,0x0d\\nclc\\nint 0x21\\nmov word ptr [results+172],ax\\npushf\\npop ax\\nand ax,1\\nmov word ptr [results+174],ax\\nmov ax,word ptr [results+12]\\nmov word ptr [results+176],ax\\nxor bx,bx\\nmov ah,0x59\\nint 0x21\\nmov word ptr [results+178],ax\\nmov word ptr [results+180],bx\\nmov word ptr [results+182],cx\\n'
s=s.replace("'mov ah,0x0d\\\\nint 0x21\\\\n'+ending",repr(reset)+"+ending",1)
s=s.replace("'api_ax':driverload.word(r,0)","'reset_ax':driverload.word(r,172),'reset_cf':driverload.word(r,174),'reset_callbacks':driverload.word(r,176),'reset_extended':r[178:184].hex(),'api_ax':driverload.word(r,0)",1)
'''
if carry:extra=extra.replace("clc\\nint 0x21", "stc\\nint 0x21")
s=s.replace("exec(compile(s,str(base),'exec')",extra+"\nexec(compile(s,str(base),'exec')",1)
s=s.replace("'operation':'AH40 CX0 truncate at position0'", "'reset_carry_set':"+str(carry)+",'operation':'AH40 CX0 truncate then AH0D and close'",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
