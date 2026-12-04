# Automatic file timestamps

The original kernel now stamps created/truncated files from its DOS clock.
Private SFT byte 27 tracks pending automatic timestamp updates. Successful
writes/truncations mark that state; explicit AH=3Eh close updates the
on-disk last-write time/date and public SFT time fields. AH=57h explicit timestamp
setting clears the pending state so a later close retains the supplied values.
Device handles are excluded. Each close of a modified file updates the timestamp,
including closes while other duplicated references remain. The pending flag
remains set until the final reference closes or AH=57h overrides the timestamp.

`python3 tests/fileclock.py` holds IRQ0 masked in a disposable DOS guest and
sets known DOS dates/times before creation, write and close. Identical probes
on PC DOS and GPLDOS verify the creation timestamp, its retention after an
open-handle write, the updated timestamp after close/reopen and persistence of
an explicit AH=57h override. The clock's tick truncation and FAT's two-second
resolution are reflected in the fixed expected values. Host assertions check
file data, final on-disk timestamp, FAT mirrors and unchanged source images.
Hashes and captured time/date words are recorded in `build/fileclock-results.json`.

`python3 tests/aliasclock.py` duplicates a modified handle, changes the clock,
closes the original, then queries the remaining alias. PC DOS updates its time
on that intermediate close. After another clock change, final closure updates
the time again. A second variant replaces the last alias with NUL using AH=46h
and observes the same update. Both variants pass on PC DOS and GPLDOS, including
the subsequent explicit timestamp override and file-data checks. Captured
values and hashes are in `build/aliasclock-results.json`.

Process termination now invokes the same timestamp update before releasing
each handle reference. It publishes the private SFT before nested clock calls,
so INT21's public-table import cannot undo preceding cleanup decrements. FCB
owner reclamation deliberately does not publish pending FCB metadata; see below. Cleanup continues releasing references
after an I/O failure; critical-error handling during termination remains open.

`python3 tests/exitclock.py` runs an original child that writes a file, changes
the clock and exits with the file still open. The parent checks exit status,
reopens the file and verifies its timestamp. A second case leaves two aliases
and another modified file open. Both files receive the termination timestamp.
The parent renames the first file and restores its name, checking that cleanup
left no blocking SFT references. Both variants match PC DOS. The parent keeps
IRQ0 masked through cleanup and restores its original mask afterward, giving
fixed timestamp expectations. Captured values and parent/child hashes are in
`build/exitclock-results.json`. Existing FCB, boot, memory, process and handle
regressions also pass.

`python3 tests/fcbclock.py` establishes different FCB semantics. On PC DOS,
explicit FCB close preserves the creation timestamp, or writes the caller's
edited FCB time/date. A created FCB file left open at process exit retains its
creation timestamp and zero directory length/starting cluster, despite the
record write having allocated one cluster. The allocation remains unpublished
in the observed fixture. GPLDOS now matches all three cases. FCB SFT records
retain pending cluster/size metadata during record operations and publish it on
explicit close, using the FCB's timestamp fields. Unchanged FCB close performs
no disk write, preserving the existing read-only reboot probes. Owner cleanup
releases the reference without committing that pending metadata. The test
checks payload, timestamps and newly allocated clusters, and records hashes in
`build/fcbclock-results.json`.

For a modified FCB, close now also publishes the caller's edited 32-bit size
field. The probe sets lengths 0, 2 and 8 after writing four bytes. PC DOS retains the original
single allocated cluster in all three cases, including size zero; it does not
zero the extra bytes when size is enlarged. GPLDOS matches lengths and allocation
behavior. Tests compare written payload bytes only, because unwritten bytes
differ between fixture media. Reopened, otherwise unmodified FCBs instead
ignore caller size/time edits on close in the reference probes; publication
requires pending modifications. GPLDOS follows that distinction.

This is initial coverage. Broader FCB close/exit combinations,
independently opened handles, empty-file close, commit semantics, protected
media and close failures, FAT16-specific timestamp probes, public SFT flag
compatibility and consistent snapshots across midnight remain open. Existing
write/FCB probes are regressions for their own assertions, not proof of complete
automatic timestamp semantics. Directory timestamps and additional FAT timestamp
fields are not covered by this implementation.
