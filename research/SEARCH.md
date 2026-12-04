# Root-directory queries and searches

AH=43h/AL=0 reads attributes from the real FAT12 root entry. Attribute writes
remain denied. AH=3Bh accepts the supported root path and dot forms; missing or
unsupported subdirectories return path-not-found. An explicit A:/B: prefix does
not change the default drive. AX=4408h identifies these BIOS floppies as removable;
AX=4409h reports them as local, with BL=0 referring to the default drive.

AH=4Eh/4Fh now search the standard FAT12 root directory. The parser accepts
case-insensitive 8.3 patterns with `?` and field-local `*` expansion. Matching
records supply attribute, FAT time/date, 32-bit size and terminated 8.3 filename
in the public 43-byte DTA layout. Hidden/system/directory filtering and
volume-label-only searches use the requested attribute mask. Deleted entries
are skipped. Directory-chain traversal and current-directory updates are now covered by
[WRITE.md](WRITE.md).

The first 21 DTA bytes hold private search state: drive, pattern, attributes and
next root-entry index. The kernel uses scratch state only during a call; the DTA
is authoritative between calls. Separate DTAs can interleave searches, and a
search retains its original drive when the default drive changes. Search
exhaustion returns error 18. A native DTA buffer that would wrap its segment is
rejected. These interfaces follow Microsoft's [MS-DOS system-call reference](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/).

## Verification

`DIRQUERY.COM` passes unchanged on GPLDOS and supplied PC DOS. It checks ordinary
and missing-file attributes, root/dot directory changes, failed changes without
a default-drive change, removable/local-drive queries, invalid drive errors,
an exact file search, its 70,037-byte size, search exhaustion, and a zero-byte file.

`FINDTEST.COM` also passes unchanged on both. `tests/searchdata.py` installs
identical original fixtures into disposable disk copies: archive/read-only,
hidden, system, directory and volume entries with known sizes/timestamps, a
deleted entry, and an artificial short entry with attribute 0Fh. The probe checks
`?` and `*` patterns, exact attribute filtering, no duplicates, metadata, a DTA
boundary canary, independent interleaved searches, original-drive retention,
and rejection of wildcards by ordinary file opens.

The first implementation skipped all attribute-0Fh entries. PC DOS instead
returned the artificial 0Fh fixture during a volume-label search because the
volume bit is set. The search now matches that observation. This is an artificial
short-entry test, not a claim to implement VFAT long filenames.

Run `make test reference-test`. `tests/searches.py` uses a temporary GPLDOS image;
the PC DOS harness uses a temporary reference image. Both leave source media
unchanged. The test fixtures are not included in the ordinary distributable image.

## Limits and Windows observation

The initial root-only limits below have been extended by [WRITE.md](WRITE.md):
nested paths, searches and directory creation on a small C: are now tested.
Ordinary file writes, attribute changes, long filenames, character-device searches
and the full set of DOS path/error edge cases remain unfinished.
Private DTA bytes are original implementation data, not a reproduced DOS-internal
layout for programs that inspect reserved bytes directly.

`make windows-probe` still reaches the welcome screen. Unsupported-call markers
for AH=3Bh, AH=43h, AH=4Eh and AX=4408h are gone from the bounded capture; ordinary
missing-file errors remain. Unsupported redirector, memory-strategy/UMB and DPB
calls remain visible. This does not establish that all Setup paths using the new
services succeeded.

`python3 tools/winprobe.py --continue-setup` first observes the welcome text,
then sends one ENTER and records `build/windows-continue.json`. The captured
screen offers Express Setup and Custom Setup. Both floppy images remain
read-only, with no hard disk; this is not an installation or Windows-mode pass.

## Character-device searches and native kernel investigation

The IF oracle exposed that native FindFirst succeeds on device names. Before
extending the kernel, existing runtime-backed kernel exports and the saved INT21
dispatch were inspected. A broad public-service seeded pass now resides in
`build/pcdos-kernel-whole-v1`: 401 exported bodies, zero reported decompiler
failures, 92 indirect-flow sites and 49 unclassified ranges (38,805 bytes).
The captured 64 KiB CS0006 window contains both code and data. DS/SS00EE are
context assumptions backed by the capture; other segments, INIT/discarded code,
far/indirect entries, FLAGS and boundaries remain unresolved. This is continued
whole-program investigation, not full kernel recovery.

INT21/4E enters CS0006:5D3C and calls the search machinery at CS0006:6A78.
Ghidra sometimes prints a near target as a flat 0000 address: subtract 0060h
from that physical address to express it as a CS0006 offset. The device path
at 6ADEh and the directory-like result copy around 6B23h have unresolved register
inputs in pseudocode. Native measurements therefore establish the public result
contract rather than assuming those decompiled variables are exact.

Original `src/search.inc` now looks up exact device basenames in the linked
character-device list, including loaded devices, with NUL and COM1/LPT1 alias
handling. A volume-label-only search bypasses device results. Device extensions
are ignored; wildcard basenames do not enumerate devices. Valid directory paths
are checked first; missing-directory and unmapped-drive FindFirst paths return
3. Successful FindFirst/FindNext results now report AX=0. Device searches finish
with FindNext error 18.

Native device DTA results have attribute 40h, current packed DOS time/date, a
basename without an extension, and a surprising size field: its low word is the
device-header segment, with high word zero. The clone reports its own header's
segment rather than hardcoding native addresses. `searchdevicereference.py`
sets the DOS clock, captures all DTA bytes and full statuses, and independently
walks the public linked device list to verify that segment. Device basenames are
copied as eight padded bytes before the terminator is inserted, matching the
observed write footprint. Reserved search bytes remain original implementation
state and are not claimed to match PC DOS internals.

`make search-device-test` compares twenty default-device cases and twenty-two
cases with the original GLTEST character driver loaded on both systems. It
checks status words, attribute/time/date/name bytes, post-result canaries,
extension/wildcard/path handling, volume masks, and header-segment coherence.
`build/search-device-validation.json` records the scope. Other aliases, unusual
paths, private DTA layout, and wider device/FCB behavior remain compatibility
work; these tests do not close the filesystem or kernel gates.
