# Clean FAT-sector participation in the original shared cache

The isolated fatreadcache candidate extends the rootcache candidate. It is an
incremental shared-cache implementation, not complete metadata writeback.

## Behavior

FAT12/FAT16 entry reads now touch the corresponding primary-FAT sectors in the
reserved volume/LBA-tagged pool when the private FAT image has no pending edits.
A cache hit restores the sector into that image and promotes access recency.
A miss can fill from the already mounted, clean private image into a free/clean
pool slot. FAT entries carry a distinct internal type. Both sectors are covered
when a FAT12 packed entry word crosses a512-byte boundary.

Before modifying an entry, the writer invalidates its one or two cached sectors.
Pending FAT modifications remain authoritative in the existing private image;
reads skip clean-pool filling while file_fat_dirty is set. This avoids calling
pending data "clean" or accidentally restoring an older cached sector over it.
The existing whole-FAT writer remains responsible for durability and critical
error semantics. Dirty metadata does not yet share eviction/writeback with data.
Clean metadata fills still do not evict a dirty victim during a read.

## Evidence

- `fatreadcachecheck.py` builds a file whose first FAT12 entry is cluster682,
  byte offset1023, spanning two sectors. It warms the cache, damages the private
  scratch word, then reads again through DOS. The original next-cluster value685
  is restored; data remain correct. Truncation invalidates both cached sectors,
  frees the chain in both FAT mirrors and preserves neighboring packed entry683.
- The previous rootcache candidate fails the same perturbation probe with
  read error30, establishing that the positive result depends on pool backing.
- In the BUFFERS3 Ignore/extension probe, the immediate API/error/callback phase
  matches reference's data eviction. Final close order still differs; FAT
  writeback is outside the shared queue, so no full equivalence is claimed.
- A primary-copy-only truncation fault retains the measured close6/ext83 result,
  one FAT critical callback, zero cached size/cluster and invalid reclose.
- Normal FAT12/16 writes, timestamp lifecycle, A/B/C BPBs and actual candidate
  kernel limits pass. Candidate size is56317 bytes.

Machine-readable evidence: build/fatreadcache-candidate-validation.json.
Reconstruction uses the saved candidate patch series, not IBM-generated code.
The earlier poolmulti candidate completed82 selected regression scripts with
return0 and no changed inputs. Protected floppy remained excluded. A new frozen
fatreadcache integration is separate; main kernel/setup remain unchanged.

## Remaining work

Implement dirty FAT-sector records and associated mirror writes in shared
recency order, metadata-read dirty eviction with correct error propagation,
subdirectory entries, media identity and broader inactive-volume policy. Retain
raw-I/O/VERIFY separation, SFT publication contracts and measured critical-state
behavior. More full-cache/FAT16/multiple-entry fault profiles are required.
