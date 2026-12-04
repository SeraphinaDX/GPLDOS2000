# SPDX-License-Identifier: GPL-3.0-only
"""Metadata-read Abort during timestamp-only commit, including final timestamp."""
import pathlib
base=pathlib.Path(__file__).with_name('blockabort.py');s=base.read_text()
needle='        child=assemble('
insert="""        body=body.replace('mov dx,offset faultbuffer\\nmov cx,1024\\nmov ah,0x40\\nint 0x21','mov cx,0x645c\\nmov dx,0x5822\\nmov ax,0x5701\\nint 0x21',1)
        body=body.replace('mov bx,word ptr [fault_handle]\\nmov ah,0x3e\\nint 0x21','mov bx,word ptr [fault_handle]\\nmov ah,0x68\\nint 0x21',1)
"""
assert s.count(needle)==1;s=s.replace(needle,insert+needle)
old='            try:return ordinary(image,expected,commands,**kwargs)'
new="""            try:
                output=ordinary(image,expected,commands,**kwargs)
                view=Volume(image.read_bytes());entry=view.lookup('FAULT.DAT')
                targets['native' if native else 'reference'].update(time=entry['time'],date=entry['date'],file_sha256=hashlib.sha256(view.read_file('FAULT.DAT')).hexdigest())
                return output"""
assert s.count(old)==1;s=s.replace(old,new,1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
