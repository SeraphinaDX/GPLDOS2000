# SPDX-License-Identifier: GPL-3.0-only
"""Abort during deferred truncation's queued FAT flush, observed by EXEC parent."""
import pathlib
base=pathlib.Path(__file__).with_name('blockabort.py');s=base.read_text();needle='        child=assemble('
insert="""        old='mov dx,offset faultbuffer\\nmov cx,1024\\nmov ah,0x40\\nint 0x21'
        assert body.count(old)==1
        body=body.replace(old,'xor cx,cx\\nmov ah,0x40\\nint 0x21',1)
        ending='mov bx,word ptr [fault_handle]\\nmov ah,0x3e\\nint 0x21\\n'
        assert body.endswith(ending)
        body=body[:-len(ending)].replace('push ds\\nlds dx,dword ptr [old13]',ending+'push ds\\nlds dx,dword ptr [old13]',1)
"""
assert s.count(needle)==1;s=s.replace(needle,insert+needle,1).replace("lba=v.cluster_offset(entry['cluster'])//v.bps","lba=v.reserved+(entry['cluster']*3//2)//v.bps",1)
needle='            try:return ordinary(image,expected,commands,**kwargs)';replacement="""            try:
                result=ordinary(image,expected,commands,**kwargs)
                current=Volume(image.read_bytes());entry=current.lookup('FAULT.DAT');data=current.read_file('FAULT.DAT')
                targets['native' if native else 'reference'].update(file_size=len(data),cluster=entry['cluster'],file_sha256=hashlib.sha256(data).hexdigest())
                return result"""
assert s.count(needle)==1;s=s.replace(needle,replacement,1).replace("'metadata_read':args.metadata_read","'operation':'zero truncate then close; queued FAT Abort','metadata_read':args.metadata_read",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
