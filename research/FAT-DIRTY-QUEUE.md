# Dirty FAT sectors in the shared recency queue

The isolated fatqueue candidate follows the measured buffer copy association and
recency behavior. Its assembly is original; recovered IBM C/assembly remains
research-only and is not part of GPL-DOS source or setup media.

## Implemented path

FAT12/FAT16 modifications refresh pool entries for the affected primary sectors,
including both halves of a FAT12 word crossing a sector boundary. Queued entries
carry logical volume, FAT type, mirror count and sector stride. The existing
private FAT image remains the working image and supports a per-volume fallback
when all modifications cannot be represented in available slots.

Shared flush dispatches by entry type. FAT writes use metadata critical flags,
attempt associated copies, repeat the failed request on Retry, preserve a
failure if any copy fails, retire the entry and update pending state. Shared
flush accumulates failures while visiting remaining selected-volume entries;
the SFT publication path still determines whether directory publication follows.
The legacy whole-image writer retires cached FAT records before taking over,
avoiding a second stale queue write. Pool initialization conservatively retains
bootstrap pending state and migrates any bootstrap data sector. Once initialized,
ordinary reads never use an untagged stale staging fallback after a pool miss.

Queued-FAT Abort discards affected pool state and pending fallback state before
process cleanup. Broader media/volume policy remains unfinished.

## Verification

- Default-buffer allocation Ignore probe now matches the original callback
  sequence: old data, FAT copy1, FAT copy2, new data, directory. Both systems have
  zero writes/callbacks before AH40 returns. Prior extended-error state differs.
- BUFFERS3 matches the pre-return data callback, API/extended error fields and
  subsequent complete callback order in the same fault scenario.
- All-write truncation Fail matches both FAT callbacks then directory, close6/
  ext83 and handle release. Recovering Retry matches one FAT callback, successful
  zero-size file and close carry/extended state (successful AX differs).
- Primary-copy-only failure retains close6/ext83 even if the mirror succeeds.
- `probes/queuedfatabort.py` traps during a deferred truncate's FAT flush from
  an EXEC child. Both return0200, restore handler/idle state, reclaim SFTs, EXEC
  another child7, and finish with the same empty directory entry/file hash.
- Normal FAT12/FAT16 writes, timestamps, A/B/C BPBs and actual kernel-size checks
  pass on the final56875-byte binary. A frozen selected regression run is active.

Evidence: build/fatqueue-candidate-validation.json. Main kernel/setup unchanged.

## Remaining gaps

A full pool still uses the full-image fallback rather than propagating dirty
metadata eviction through every read/update caller. BUFFERS1/2 policy therefore
remains incomplete. FAT16 multi-volume ownership, subdirectory participation,
media identity and more multiple-entry failure cases need coverage. Dirty
FAT-record payload/boundary introspection and bootstrap driver-write profiles
need additional checks. No broad compatibility or completed kernel claim follows
from these focused profiles; protected-floppy remains excluded from integration.
