# SPDX-License-Identifier: GPL-3.0-only
"""Truncate A, query B, optionally reset, then close A."""
import pathlib,sys,tempfile,hashlib
after="--reset-after-query" in sys.argv
if after:sys.argv.remove("--reset-after-query")
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
import driverload
from mkvol import blank
base=pathlib.Path(__file__).with_name('truncatereset.py');s=base.read_text()
needle="reset='mov ah,0x0d";assert s.count(needle)==1
s=s.replace(needle,"reset='mov dl,2\\\\nmov ah,0x36",1)
if after:
 s=s.replace("mov ah,0x36", "mov ah,0x36\\\\nint 0x21\\\\nmov ah,0x0d",1)
s=s.replace('AH40 CX0 truncate then AH0D and close',('AH40 CX0 truncate then AH36 B query then AH0D and close' if after else 'AH40 CX0 truncate then AH36 B query and close; reset fields mean B query'),1)
original_boot=driverload.boot
with tempfile.TemporaryDirectory(prefix='gpldos-truncatedrive-') as t:
 extra=pathlib.Path(t)/'b.img';extra.write_bytes(blank((ROOT/'build/boot.bin').read_bytes(),None));before=extra.read_bytes()
 def boot_with_b(*args,**kwargs):
  kwargs.update(extra_image=extra,extra_floppy_writable=True)
  return original_boot(*args,**kwargs)
 driverload.boot=boot_with_b
 try:exec(compile(s,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})
 finally:driverload.boot=original_boot
 assert extra.read_bytes()==before,'B changed during read-only space query'
 print('B volume unchanged',hashlib.sha256(before).hexdigest())
