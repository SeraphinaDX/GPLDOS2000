# Temporary file creation

The original kernel routes INT 21h AH=5Ah to `src/tempfile.inc`. It appends a
backslash if the caller's prefix lacks one, then generates an eight-character
filename without an extension in the caller's writable buffer. Creation uses
AH=5Bh with the caller's attributes; an existing-name error advances the original
32-bit hexadecimal sequence and retries. Other errors propagate. The returned
handle remains open for the caller. This generator is original; it does not
reproduce PC DOS's varying eight-letter names.

`python3 tests/tempfiles.py` assembles an original COM probe and runs it on
PC DOS and GPLDOS disposable FAT12 images. Both accept empty, A: and A:\ prefixes
and return a generated root pathname; a missing relative parent fails with
error 3. Each successful handle receives four bytes and is closed. Host checks
verify distinct eight-character names, content, hidden/archive attributes,
coherent FAT mirrors and unchanged source images. The fixture pre-creates
00000001 to force a known GPLDOS collision; that file remains intact.

The same probe repeats after reboot. GPLDOS's sequence restarts, skips all
persistent collisions and creates additional names. Both runtimes pass
checks that new names differ from the first run and that earlier file data and
metadata remain unchanged. Captured names, errors and source/probe hashes are
recorded in `build/tempfile-results.json`.

The expanded suite executes six requests per boot, including dot and drive-dot
prefixes, from both the root and a SUB directory. Empty and drive-only prefixes
still generate root paths from SUB; dot and drive-dot prefixes generate files
inside SUB. These observations match on both runtimes. The same cases pass on
FAT16 C:, using a 24 MiB MBR partition for PC DOS and the supported unpartitioned
layout for GPLDOS. All eight runtime/geometry/current-directory combinations
repeat after reboot, checking five new files per successful invocation and
preservation of earlier files. The probe restores A: before returning so the
common QEMU command harness can recognize its prompt.

This is initial coverage. Long/invalid
prefixes, caller buffer boundaries, exhausted handles, full/protected media,
sharing and cross-process behavior remain open. The current scan accepts at
most 120 prefix bytes and rejects prefixes whose end leaves insufficient
segment space for the separator and nine name bytes. A call currently attempts
at most 65535 names. These are implementation bounds, not recovered PC DOS
limits. Failed calls can modify the caller's pathname buffer, as the reference
missing-parent probe also does.
