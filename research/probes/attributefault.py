# SPDX-License-Identifier: GPL-3.0-only
"""Reuse targeted authored BIOS hook to observe pathname attribute writes."""
import pathlib,sys
base=pathlib.Path(__file__).with_name('blockcritical.py')
source=base.read_text()
old="mov cx,0x645c\\nmov dx,0x5822\\nmov ax,0x5701\\nint 0x21"
new="mov dx,offset faultname\\nmov cx,1\\nmov ax,0x4301\\nint 0x21"
assert source.count(old)==1
if '--no-fault' in sys.argv:
 sys.argv.remove('--no-fault')
 source=source.replace("tail=TAIL.replace(","tail=TAIL.replace('cmp dl,0','cmp dl,0xff',1).replace(",1)
source=source.replace(old,new)
source=source.replace("'date':Volume(image.read_bytes()).lookup(file_path)['date']", "'date':Volume(image.read_bytes()).lookup(file_path)['date'],'attribute':Volume(image.read_bytes()).data[Volume(image.read_bytes()).lookup(file_path)['offset']+11]")
source=source.replace("'scenario']={**vars(args)","'scenario']={'operation':'pathname attribute setter',**vars(args)")
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
