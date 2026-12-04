# Initial file creation and writes

C: now supports AH=3Ch file creation/truncation, write/read-write opens through
AH=3Dh, and disk-file writes through AH=40h. A:/B: now also support protected/writable BIOS media; see [FLOPPYWRITE.md](FLOPPYWRITE.md). SFT records
retain directory-entry identity so each write can publish the first cluster,
length and attributes. Existing aliases share position and length; Disk metadata
is refreshed for independently opened handles. Creation checks JFT/SFT capacity
before destructive truncation and denies existing read-only files/directories.

Writes allocate and zero FAT12/FAT16 clusters, preserve existing bytes during
partial-sector overwrites, extend through gaps, and update position by the number
of caller bytes actually written. Zero-length writes truncate or extend at the
current position. Truncation validates chains and releases their unused tails.
A full disk returns a short byte count with carry clear for ordinary data writes.
AH=43h attribute changes and AH=57h time/date queries/updates now work on C:.
AH=68h validates/commits a handle; AH=0Dh has no pending DOS buffers to flush
because this initial implementation publishes data/FAT/metadata synchronously.
The interfaces follow Microsoft's [MS-DOS system-call reference](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/).

## Validation

`make test reference-test` includes `tests/writes.py`. The standalone
`WRTTEST.COM` executable runs unchanged on native FAT12 and FAT16 C: volumes and
on a writable temporary PC DOS A: copy. An unused setup overlay is emptied only
in that temporary reference copy to make room for the original write fixture;
the supplied source image is checked unchanged.

The probe writes 72 KiB of independently generated pattern data, verifies a
32-bit end position, reads across 64 KiB using a duplicate handle, truncates at
3,001 bytes, extends through a gap, overwrites across a sector boundary, sets and
gets a fixed timestamp, commits/closes/reopens, tests read-only protection and
attribute clearing, and recreates a second file to zero length. It commits the
writer and reopens a separate reader before checking the truncated length; an
initial immediate-coherence assumption was rejected by the PC DOS comparison.

Independent host inspection verifies exact native content, both FAT copies,
zero-filled gaps, timestamps, zero-length files without allocated clusters, and
no excess clusters after truncation/recreation. A second boot checks persisted
content without changing the image. PC DOS content checks cover bytes the caller
actually wrote, not unspecified gap contents.

`WRTFAIL.COM` checks full-disk handling with one remaining cluster. Native DOS
uses it in the first oversized request; PC DOS returns a zero-byte short write
for that request. The shared probe accepts either documented short count, retries
a request that fits, and then checks a completely full disk returns zero with
carry clear. Saved data is checked independently. Another native case exhausts
the process handle table and verifies failed creation leaves an existing file
byte-identical. `build/write-results.json` records executable/source hashes and
console evidence.

## Current boundaries

This is synchronous single-system filesystem support, not a complete sharing,
locking or crash-recovery implementation. General media/device-write failures
are not transactionally rolled back. Directory-chain growth, full DOS path/device semantics and comprehensive metadata-error compatibility
remain unfinished. New timestamps start at zero unless set explicitly. Gap
contents are initialized to zero, while DOS does not promise a particular gap
pattern. Full-disk zero-length extension and interrupted-write recovery have not
been established by the shared oracle.

The Windows observation tool accepts `--settle-seconds 10` to observe longer
after an unsupported call instead of stopping almost immediately. The run is
still bounded, and a saved destination is an investigation artifact rather than
a Windows acceptance-test pass. Supplied vendor files copied into that snapshot
retain their existing rights and are excluded from the original-source GPL grant.

## Windows copy result

The longer bounded run writes `C:\WINDOWS\SYSTEM\TEMP.000`, 97,936 bytes, with
an MZ signature. Independent host traversal reads the whole FAT chain, and both
FAT copies agree. Its SHA-256 is
`b962e6787daaa2afb14dc56c854c00159410ac50e2d5ba902b9052ee3080000d`.
At this stage Setup called unsupported AH=56h (rename) and AH=41h (delete) and
displayed the COMMDLG.DLL read-only-file dialog. Those operations now have the
shared probes and later observations in [RENAME.md](RENAME.md). There is no installed COMMDLG.DLL yet; the
message is not evidence of an actual read-only target. AH=34h (InDOS pointer)
and AX=6601h (code-page query) are also still unsupported. The saved snapshot
contains supplied vendor payload bytes and is not part of the original-source
GPL grant. This demonstrates a completed temporary-file write, not successful
Windows installation or enhanced-mode operation.
