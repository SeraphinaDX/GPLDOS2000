# DOS directory renaming

AH=56h now renames C: directories within their existing parent, as supported by
DOS 3.x. The directory entry keeps its identity, attributes, timestamp, size and
first cluster; only its 8.3 name changes. The directory contents, descendants,
file data and FAT allocation remain unchanged.

This API moves regular files between directories, but does not move subdirectory
entries between parents. Microsoft's [MS-DOS Encyclopedia, directory-entry
operations](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section2/)
explicitly distinguishes those operations. The initial implementation attempted
directory moves; that extension was removed after the PC DOS reference rejected
them and the Microsoft contract was checked. A future command-level directory
move is separate work, not an extra meaning assigned to INT21/AH=56h.

Existing destinations, root-directory names and cross-parent directory moves are
rejected. Attempts to put a directory inside itself or a descendant are therefore
also rejected without changing disk state. The current directory itself cannot
be renamed. Native code reports error 16 for that same-parent operation; the
shared probe accepts the reference's access-denied/current-directory error
outcomes and requires that the directory and cached path remain intact.

Renaming an ancestor of the current directory is allowed. The successful
operation resets that drive's current directory to its root, matching the tested
PC DOS behavior. Both the cluster cache and DOS-visible CDS/path are updated.
The bounded parent walk validates cluster bounds and basic `..` structure before
using ancestry. Failed operations do not reset the current-directory cache.

Open regular files still cannot be renamed directly, but an open child file does
not prevent renaming its containing directory. Its directory-entry sector and
SFT identity remain valid because the directory's own cluster chain does not
move. This distinction has a shared executable probe.

## Evidence

`make test` includes `tests/dirrenames.py`. Identical DIRREN.COM binaries run on
native FAT12/FAT16 C: volumes and a disposable writable PC DOS A: copy. Calls use
AX=5600h for reproducible rename inputs. The probe covers:

- Nonempty directory rename, including a read-only descendant file.
- Existing-name, directory-move, self-nesting and current-directory rejection.
- Cached current-path preservation on rejection and reset after ancestor rename.
- An open descendant handle remaining readable after its parent is renamed.
- Payload, timestamp and attribute preservation, then verification after reboot.

Independent host inspection verifies both FAT copies, exact FAT-byte equality
before/after renaming, stable directory/subdirectory/file cluster identities,
physical `.`/`..` links and absent old names. Rejected-operation runs leave the
entire native image unchanged. Reboot verification also leaves it unchanged.
`build/dirrename-results.json` records program/boot/reference hashes, emulator
settings, consoles and final entries. Supplied source media stay unchanged.

This does not complete directory/path compatibility, sharing, general writable
media or crash recovery. The full DOS foundation remains governed by
[FOUNDATION.md](FOUNDATION.md); Windows installation is still the final acceptance
work after those gates.
