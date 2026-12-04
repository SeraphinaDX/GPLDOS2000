# SPDX-License-Identifier: GPL-3.0-only
"""Truncate-close fault in only the primary or secondary FAT's edited sector."""
import pathlib,sys,inspect,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
import driverload
second='--second-fat' in sys.argv
if second:sys.argv.remove('--second-fat')
# A one-copy fault intentionally permits unequal mirrors. Preserve every other
# source/driver/config invariant and record the raw mirror hashes below.
run_source=inspect.getsource(driverload.run);assert run_source.count(' and v.mirrors_equal()')==1
exec(compile(run_source.replace(' and v.mirrors_equal()','',1),str(ROOT/'tests/driverload.py'),'exec'),driverload.__dict__)
base=pathlib.Path(__file__).with_name('truncatefault.py');s=base.read_text()
extra='''
needle='ci,within=divmod(args.sector_offset,v.spc);lba=v.cluster_offset(clusters[ci])//v.bps+within'
assert s.count(needle)==1
s=s.replace(needle,needle+"\\n   lba=1+(clusters[0]*3//2)//v.bps"+SECOND,1)
s=s.replace("'size':len(data),'changed_bytes'", "'fat_mirrors_equal':Volume(image.read_bytes()).mirrors_equal(),'fat_copy_hashes':[hashlib.sha256(image.read_bytes()[(1+i*int.from_bytes(image.read_bytes()[22:24],'little'))*512:(1+(i+1)*int.from_bytes(image.read_bytes()[22:24],'little'))*512]).hexdigest() for i in range(2)],'size':len(data),'changed_bytes'",1)
'''
extra=extra.replace('SECOND',repr("+int.from_bytes(v.data[22:24],'little')" if second else ''))
s=s.replace("exec(compile(s,str(base),'exec')",extra+"\nexec(compile(s,str(base),'exec')",1)
s=s.replace("'operation':'AH40 CX0 truncate at position0'","'faulted_fat_copy':"+repr('secondary' if second else 'primary')+",'operation':'AH40 CX0 truncate at position0; one FAT sector fails'",1)
exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
