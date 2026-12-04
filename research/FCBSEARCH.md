# FCB search services

The original kernel now routes INT 21h AH=11h/12h to an initial FCB
find-first/find-next implementation in `src/fcbsearch.inc`. It reuses the shared
filesystem search and stores its 21-byte private cursor in the input FCB's
reserved area at offset 12. No IBM implementation code is included.

`python3 tests/fcbsearches.py` builds an original COM probe and runs it on
disposable copies of PC DOS disk01 and GPLDOS in QEMU. The measured standard
FCB result is a one-based drive byte followed by the matching raw 32-byte
FAT directory entry. Both runtimes pass exact-name first match, wildcard
continuation to a second file, AL=FFh at exhaustion, and preservation of the
128-byte output buffer on an exhausted search. The probe checks filenames,
attributes, sizes and untouched trailing bytes; timestamps and allocation
cluster values depend on each fixture image and are not compared across images.

The expanded probe also verifies extended FCB results: FFh, five zero bytes,
the requested search attribute and then the standard result. Nonzero reserved
bytes in the input header are not copied. Standard and extended attribute-zero
searches exclude hidden files; requested hidden/system bits admit their own
class without admitting the other class. Read-only files remain searchable,
and requesting hidden files still admits ordinary files. A copied standard FCB
continues the wildcard search from a different address. Both
runtimes pass these cases. `build/fcbsearch-results.json` records probe and
source hashes, parameters and captured result bytes; original images are checked
unchanged and resulting FAT mirrors are checked for equality.

The suite now includes 32 runtime executions. Additional cases search a
24 MiB FAT16 C: volume and FAT12/FAT16 subdirectories containing two wildcard
matches. PC DOS uses an MBR partition at LBA 63; GPLDOS uses its currently
supported unpartitioned volume layout. Both return drive 3 for C: results and
drive 1 for A: results. Changing the selected drive's current directory back
to its root between find-first and find-next still returns the second match
from the original subdirectory on both systems. The FAT16 search target is
checked byte-for-byte unchanged after each run. FAT12 probes write their result
file into the disposable boot image, outside the search data files.

This is initial coverage, not completion. Full attribute combinations and
volume-label rules, caller register/flag contracts, interleaved cursors,
DTA boundaries, directory-chain boundaries, media changes and cross-process behavior
still need reference probes. Output-boundary checks are implemented but not yet
verified by this probe. Search reserved bytes are private to GPLDOS and are not claimed to match
PC DOS internal cursor bytes. Initial FCB rename coverage is recorded in [FCBRENAME.md](FCBRENAME.md).
