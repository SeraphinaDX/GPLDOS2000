# SPDX-License-Identifier: GPL-3.0-only
"""Targeted FAT-copy Abort during existing creation, observed from EXEC parent."""
import pathlib,sys
second='--second-fat' in sys.argv
if second:sys.argv.remove('--second-fat')
base=pathlib.Path(__file__).with_name('blockabort.py');source=base.read_text()
needle='        child=assemble('
insertion="        body=body.replace('mov dx,offset faultbuffer\\nmov cx,1024\\nmov ah,0x40\\nint 0x21','mov dx,offset createname\\nxor cx,cx\\nmov ah,0x3c\\nint 0x21',1)\n        tail+='\\ncreatename: .asciz \\\"CRFAULT.DAT\\\"\\n'\n"
assert source.count(needle)==1;source=source.replace(needle,insertion+needle)
source=source.replace("('FAULT.DAT',b'Q'*4096)","('FAULT.DAT',b'Q'*4096),('CRFAULT.DAT',b'R'*4096)",1)
source=source.replace("lba=v.cluster_offset(entry['cluster'])//v.bps","lba=v.reserved+"+('v.fat_sectors+' if second else '')+"(v.lookup('CRFAULT.DAT')['cluster']*3//2)//v.bps",1)
source=source.replace("'metadata_read':args.metadata_read", "'operation':'existing creation FAT Abort','second_fat':"+repr(second)+",'metadata_read':args.metadata_read",1)
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
