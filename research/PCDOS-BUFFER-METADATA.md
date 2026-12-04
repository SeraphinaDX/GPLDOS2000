# Metadata participation in the original buffer cache

These findings extend PCDOS-BUFFER-DISASSEMBLY.md and its frozen code/data mapping.
Ghidra export v3 contains15 targeted routines, including six additional metadata
access/update helpers. Generated C retains the earlier register/carry/overlap
limitations; the following claims are tied to verified assembly bytes.

## Classified buffer access

- At0006:7422, the directory access helper sets flag04h in the selected entry.
  The SFT-directory helper0006:6D79 calls generic lookup at6D9D, marks04h at6DA9,
  and derives the directory-record address from payload+14h plus32*entry-index.
- At0006:881C, the file-data helper calls generic lookup at882C and marks08h at
  884A. The write-copy routine uses this bit to permit Ignore for data requests.
- FAT-entry lookup0006:91EB computes the FAT byte position from a cluster index,
  accounts for FAT12/FAT16 and sector size, and enters shared lookup at9511 with
  SI=1. Generic fill invokes FAT-read fallback742F and assigns type02h; that
  fallback tries mirror copies using the DPB copy count and sector stride.
- Generic lookup records copy count and stride from the DPB when SI is nonzero;
  ordinary access uses count1/stride0. This accounts for FAT mirrors using the
  same cache list as ordinary sectors rather than separate full-FAT publication.
- FAT-entry update0006:9146 adjusts packed or word entries, then checks dirty40h
  and increments the global dirty count only on the clean-to-dirty transition
  (9177..9187). Its FAT12 sector-boundary path can obtain another cached sector
  and mark that entry dirty too (91B5..91CF).

The inspected ranges9146..91E4,91EB..9294,7422..7475,881C..8857 and6D79..6DBD
match their original IBMDOS.COM file bytes using origin3D60. No code was copied
from these routines into the original GPL-DOS implementation.

## Isolated clean-root-cache implementation

The rootcache candidate inserts clean fixed-root directory sectors into the
same reserved pool as dirty data. Clean hits are promoted using original serial
recency representation. Data preparation may recycle an old clean entry without
I/O. The current metadata-fill stage uses a free/clean slot and deliberately
does not evict dirty data during a metadata read; that error-propagation path
still requires implementation. FAT and subdirectory sectors are not included.

Writes invalidate matching clean entries while preserving dirty data overlays
for raw-I/O behavior. Reset and detected media changes purge clean entries.
Clean entries from another logical volume can be reclaimed without writing;
a foreign dirty entry is not flushed using the wrong volume geometry.

`rootcachecheck.py` observes zero physical root reads on a warm lookup and two
after reset. The previous candidate fails the warm-read check (2 then4 requests).
The B-drive one-buffer staging-corruption test also passes, covering clean-entry
reclamation across volume selection. Normal writes, timestamps, BPB and actual
kernel-limit checks pass. The BUFFERS2 allocation probe matches pre-return data
eviction but final close callbacks still differ because FAT capacity is absent.
Evidence: build/rootcache-candidate-validation.json. Main source/setup remain
unchanged; this is not complete CONFIG BUFFERS compatibility.
