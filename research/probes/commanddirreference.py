# SPDX-License-Identifier: GPL-3.0-only
"""PC DOS DIR formatting/switch oracle on a controlled nested FAT12 fixture."""
import struct,sys
from commandmatrix import ROOT,run,entry
BODIES={
'default':'DIR TROOT',
'bare':'DIR TROOT /B',
'wide':'DIR TROOT /W',
'lower':'DIR TROOT /L',
'all':'DIR TROOT /A',
'directories':'DIR TROOT /A:D',
'files':'DIR TROOT /A:-D',
'hidden':'DIR TROOT /A:H',
'system':'DIR TROOT /A:S',
'hidden-system':'DIR TROOT /A:HS',
'not-hidden':'DIR TROOT /A:-H',
'name-sort':'DIR TROOT /ON',
'reverse-name':'DIR TROOT /O-N',
'extension-sort':'DIR TROOT /OE',
'size-sort':'DIR TROOT /OS',
'date-sort':'DIR TROOT /OD',
'group-sort':'DIR TROOT /OG',
'default-sort':'DIR TROOT /O',
'combined-sort':'DIR TROOT /O:GEN',
'all-bare':'DIR TROOT /A /B',
'lower-bare':'DIR TROOT /L /B',
'recursive':'DIR TROOT /S',
'recursive-bare':'DIR TROOT /S /B',
'recursive-dir':'DIR TROOT /S /A:D /B',
'wildcard':'DIR TROOT\\*.TXT',
'star':'DIR TROOT\\*',
'noext':'DIR TROOT\\NOEXT',
'explicit':'DIR TROOT\\ALPHA.TXT',
'missing':'DIR TROOT\\ABSENT.TXT',
'missing-path':'DIR ABSENT\\*.TXT',
'cwd':'CD TROOT\r\nDIR',
'cwd-bare':'CD TROOT\r\nDIR /B',
'drive':'DIR A:TROOT /B',
'invalid-switch':'DIR TROOT /Q',
'invalid-attribute':'DIR TROOT /A:Q',
'invalid-sort':'DIR TROOT /O:Q',
'multiple-paths':'DIR TROOT TROOT\\SUBDIR',
'negated-wide':'DIR TROOT /W /-W',
'negated-attributes':'DIR TROOT /A /-A /B',
'environment':'SET DIRCMD=/B /L\r\nDIR TROOT',
'environment-override':'SET DIRCMD=/B /L\r\nDIR TROOT /-B /-L',
}
CASES=[dict(name=name,body=body) for name,body in BODIES.items()]
def key(name):
 base,_,ext=name.partition('.');return f'{base:8}{ext:3}'.encode()
def chain(disk,cluster):
 while cluster<0xff8:
  yield cluster
  cluster=disk.get(cluster)
def prepare(disk,extra_dirs=False):
 # Keep the unused clone payload in native fixtures too, equalizing allocations.
 disk.replace('GPLCMD.COM',(ROOT/'build/command.com').read_bytes())
 serial=[0]
 def allocate(name,data,attrs=0x20,parent=None):
  temporary=f'F{serial[0]}.BIN';serial[0]+=1;disk.replace(temporary,data);pos=entry(disk,temporary);raw=bytearray(disk.data[pos:pos+32]);raw[:11]=key(name);raw[11]=attrs;struct.pack_into('<HH',raw,22,0x645c,0x5822)
  if parent is None:disk.data[pos:pos+32]=raw
  else:
   positions=[(cluster+31)*512+i for cluster in chain(disk,parent) for i in range(0,512,32)];dest=next(p for p in positions if disk.data[p] in [0,0xe5]);disk.data[dest:dest+32]=raw;disk.data[pos]=0xe5
  return struct.unpack_from('<H',raw,26)[0]
 def directory(name,parent=None):
  cluster=allocate(name,bytes(512),0x10,parent);offset=(cluster+31)*512
  # Directory entry size must be zero, though its cluster remains allocated.
  if parent is None:pos=entry(disk,name)
  else:pos=next((c+31)*512+i for c in chain(disk,parent) for i in range(0,512,32) if disk.data[(c+31)*512+i:(c+31)*512+i+11]==key(name))
  struct.pack_into('<I',disk.data,pos+28,0)
  for i,(label,number) in enumerate([('.',cluster),('..',parent or 0)]):
   p=offset+i*32;disk.data[p:p+11]=label.encode().ljust(11,b' ');disk.data[p+11]=0x10;struct.pack_into('<HHH',disk.data,p+22,0x645c,0x5822,number)
  return cluster
 root=directory('TROOT');allocate('ZETA.BIN',bytes(1024),parent=root);allocate('ALPHA.TXT',b'alpha with text\r\n',0x21,root);allocate('NOEXT',b'',parent=root);allocate('BIG.DAT',bytes(12345),parent=root);allocate('HIDDEN.SYS',b'hid',0x22,root);allocate('SYSTEM.SYS',b'syst',0x24,root);allocate('BOTH.SYS',b'both!',0x26,root);sub=directory('SUBDIR',root);directory('EMPTY',root);allocate('BETA.TXT',bytes(9),parent=sub);allocate('NEST.DAT',bytes(2),parent=sub)
 if extra_dirs:
  other=directory('ZZTOP',root);allocate('LAST.TXT',b'last',parent=other)
def finalize(disk):
 disk.data[38]=0x29;struct.pack_into('<I',disk.data,39,0x1234abcd);disk.data[43:54]=b'FIXTURE    ';disk.data[54:62]=b'FAT12   '
 for pos in range(19*512,33*512,32):
  if disk.data[pos] not in (0,0xe5) and disk.data[pos+11]&8:disk.data[pos]=0xe5
 disk.replace('FIXTURE',b'');disk.data[entry(disk,'FIXTURE')+11]=8
 free=sum(disk.get(n)==0 for n in range(2,2849));assert free>=150,free;disk.replace('PADDING.BIN',bytes((free-150)*512));assert sum(disk.get(n)==0 for n in range(2,2849))==150
if __name__=='__main__':run(([c for c in CASES if c['name'] in ['recursive','recursive-bare']]+[dict(name='sorted-recursive',body='DIR TROOT /S /ON')]) if '--traversal' in sys.argv else CASES,'dir-traversal' if '--traversal' in sys.argv else 'dir',clone='--clone' in sys.argv,runtime='GPL-DOS' if '--gpldos' in sys.argv else 'PC DOS',prepare=(lambda d:prepare(d,extra_dirs=True)) if '--traversal' in sys.argv else prepare,finalize=finalize)
