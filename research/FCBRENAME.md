# FCB rename services

INT 21h AH=17h now routes to original implementation `src/fcbrename.inc`.
The source FCB supplies the drive and padded 8.3 search pattern; the replacement
name starts at offset 17 of the standard FCB. A question mark in the replacement
retains the character at that position in the matched name. The implementation
uses the shared directory search and handle rename service, saving and restoring
the caller's DTA pointer and leaving its contents unchanged.

`python3 tests/fcbrenames.py` builds one original COM probe and runs it on
disposable PC DOS and GPLDOS FAT12 boot images. Both pass exact rename,
wildcard replacement of two files, existing-destination failure, missing-source
failure, and a wildcard search whose first match conflicts while a later match
could succeed. PC DOS stops at that first conflict and returns AL=FFh; GPLDOS
now does the same. Successful calls return AL=00h. The probe verifies that the
128-byte caller DTA remains unchanged. Host inspection checks renamed file data
and starting clusters, absence of the old names, unchanged conflicting files,
FAT mirror consistency and unchanged source images.

The expanded nine-call probe adds a wildcard operation that renames its first
match successfully before encountering a conflict on its second match. Both
runtimes return FFh, retain the first rename and leave the conflicting files
unchanged. PC DOS also permits FCB rename of a read-only file, retaining its
attribute; GPLDOS now allows that operation through the shared mutation helper
only while the internal FCB rename bridge is active. Standard FCB rename cannot
find the hidden fixture, while an extended FCB with search attribute 02h can
rename it. Both runtimes preserve the hidden attribute. These cases verify
file data, starting clusters and attributes after each operation.

The same nine-call probe now passes on FAT16 as well as FAT12. PC DOS uses a
24 MiB MBR partition at LBA 63 and GPLDOS its supported unpartitioned FAT16
layout. FCBs explicitly select C: for these cases. Host inspection verifies
preserved directory location, size, timestamps, attributes, starting cluster
and file data. FAT16 allocation tables remain byte-for-byte unchanged. Each
runtime then reboots and uses DOS attribute queries to verify expected names
and missing old names; this verification leaves both disk images unchanged.

This is initial coverage. Subdirectories, broader extended FCB/attribute behavior,
broader attribute combinations and device names, invalid replacement patterns,
copied/open FCB interactions and protected media
remain open. The current implementation has not been shown to meet the complete
PC DOS FCB rename contract. `build/fcbrename-results.json` records runtime,
source hashes and return bytes; directory and content assertions are in the test.

Abort/readonly correction: native AH56 permits renaming a read-only file.
The prior clone restricted that permission to an fcb_rename_active flag; an
FCB critical Abort bypassed the flag reset, changing later AH56 behavior.
Fresh protected-media Abort probes verify parent status0200, one-shot4D,
INT24 restoration, zero critical/InDOS state, restored per-runtime SFT count,
and subsequent EXEC status7. A follow-up read-only rename on writable A:
renames RO.DAT to BAD.DAT on PC DOS regardless of the aborted API. The old
clone rejects it after AH56 Abort but accepts it after FCB Abort. Candidate
rename-abort-v1 permits readonly source names for AH56 directly and removes
the obsolete FCB mode flag; deletion protection remains in its distinct API
path. Four protected/writable follow-up cases pass carry/error/mutation and
cleanup comparisons. Reports: `build/rename-abort-writable-validation-v1.json`
and `build/rename-abort-protected-validation-v1.json`. Each mutation is checked
byte-for-byte to be only the expected11-byte name change. Success AX remains
a raw discrepancy (native0012 versus clone5624), is not asserted by this gate,
and needs further recovery for complete indistinguishability. Keyboard
prompts, MCB leak accounting, full regressions and promotion remain open.
