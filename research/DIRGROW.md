# Directory growth and removal

Writable C: subdirectories now extend their FAT chain when every existing entry
is occupied. File creation, MKDIR and cross-directory file moves share the slot
mapper. It reuses empty/deleted slots, validates the existing chain before growth,
zeroes a new cluster before linking it, and writes both FAT copies. Root-directory
capacity remains fixed by the BPB. Sixteen-bit entry-index exhaustion is bounded.

When MKDIR must grow its parent, it needs a cluster for that growth and another
for the new child. It checks for both before changing allocation. This avoids
consuming the last cluster for an expanded parent when the child cannot be made.
An empty regular file can use the final cluster solely to extend a full parent.
These are native allocation invariants verified on disposable disks; crash-atomic
or media-error recovery is not claimed.

AH=3Ah removes an empty C: directory. It validates the entire cluster chain,
checks entries other than deleted records and actual `.`/`..` names, unlinks the
parent record, and frees the whole chain. Current directories and roots are
protected. Files, invalid paths and nonempty directories are rejected before
unlinking. Writable A:/B: copies are now covered by [FLOPPYWRITE.md](FLOPPYWRITE.md).
The API contract is described in [RBIL AH=3Ah](https://fd.lod.bz/rbil/interrup/dos_kernel/213a.html).

## Validation

`tests/dirgrowth.py` runs the original DIRGROW.COM probe on FAT12 and FAT16 C:
volumes. It creates 70 empty files under BIG and 70 child directories under DSET,
exercising both file-driven and MKDIR-driven parent growth. The independent host
parser checks every entry and both FAT copies. Each parent occupies five clusters
on the 512-byte-cluster volume and two on the 2048-byte-cluster volume. The total
allocated counts are 80 and 74 respectively.

A separate boot reopens all files and checks every child directory without
changing the image. Failed-removal probes also leave the entire image unchanged.
Cleanup removes the children and both multi-cluster parents; independent FAT
inspection confirms complete reclamation and matching mirrors.

Full-disk fixtures use a valid allocated FILLER chain and a full LIMIT directory,
with exactly one free cluster. Native MKDIR fails without changing any image byte.
Creating LIMIT/TAIL.DAT then uses that cluster for parent growth; the parent chain
is checked explicitly. A further MKDIR on the fully allocated volume again fails
without mutation. These full-disk invariants have native FAT12/16 coverage; they
are separate from the shared PC DOS behavioral comparisons.

The identical probe also runs on a writable disposable PC DOS boot copy. Shared
checks cover growth, reopen, error codes, current-directory protection, removal
and free-space restoration. PC DOS establishes error 16 for the current
directory (including a current root), error 5 for a non-current root or a regular
file, and error 3 for empty/missing paths. Source boot images remain
unchanged. `build/dirgrowth-results.json` records probe/media hashes, consoles and
independent volume observations.

Same-parent directory renaming is now tested in [DIRRENAME.md](DIRRENAME.md).
Broader BPBs/partitions,
sharing and recovery remain filesystem foundation work. These tests do not
complete the DOS foundation gates in [FOUNDATION.md](FOUNDATION.md).
