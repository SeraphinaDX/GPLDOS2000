# Experimental partial-sector data buffer

Separate databuffer candidate adds a single512-byte existing-data writeback
buffer. Partial existing-sector overwrites with VERIFY off can stay dirty;
extension/gaps/full sectors retain the existing path. Reads of the buffered
sector see its contents, and direct file reads use the sector path while dirty.
Changing the buffered sector, direct writes, close, reset and drive switches
flush it. Flush uses data-write INT24; Fail discards dirty bytes, returns83 and
uses the existing close API6/release path. This is experimental, with important
raw-I/O, media-change and VERIFY-transition contexts unverified.

Patch: `probes/databuffer-candidate.patch`, relative to fatcache. Reports:
`build/databuffer-candidate-validation.json`. Focused511-byte overwrite with an
active data-sector fault returns success/no callback and persists on later
unfaulted close, matching reference. One-byte close-only Fail matches callback
AX3F00/DI0, busy/error callback state, close6/ext83 and invalid reclose, plus
final file data. Unseeded initial extended errors and BIOS retry counts differ
and are not asserted equal. Normal regression status is recorded separately.

The single-sector policy is not a claim to implement DOS BUFFERS or a complete
media cache. Generic raw disk access and VERIFY changes can bypass or conflict
with the buffer and require explicit follow-up. No main-source promotion.

Additional focused probes verify a512-byte request at offset1 evicts the first
dirty sector and reaches the expected Fail callback/API result. Close Retry
recovers with matching data/callback state, although success AX remains
reference3E05/native3E01. `probes/bufferreadback.py` confirms a1KiB read before
close returns the dirty first byte followed by original Q bytes, with no write
fault or callback, matching reference. The first readback fixture accidentally
substituted its read count to1 along with the write count; that log is preserved
and the validated report explicitly asserts1024 returned bytes and both sector
samples. `build/databuffer-candidate-validation.json` links these reports.

Code review identifies a pending VERIFY-transition concern: fs_write's
verification read currently calls fs_read, which now overlays a dirty sector.
Verification must examine actual media rather than cached expected bytes.
A targeted dirty-buffer/VERIFY transition test is needed before changing and
validating this path. No promotion or broad buffering claim follows these tests.

The targeted `probes/bufferverify.py` reproduces VERIFY bypass after a cached
byte write: original close returns3E01/CF0 with zero physical read injections.
The separate bufferverify candidate changes only fs_write's verification read
to fs_read_uncached. Read-error and corrupted-readback modes now produce one
write critical callback, close6/ext83, and invalid reclose; disabled VERIFY
closes without injection. Each mode then reopens and overwrites the complete
sector with recovery bytes and verifies persistence/FAT/source immutability.
This tests GPLDOS's physical read-back contract, not PC DOS's verify algorithm.

Evidence: `build/bufferverify-candidate-validation.json`, baseline/fixed logs,
and `probes/bufferverify-candidate.patch`. Existing verification modes and
normal writes/fileclock pass on the same hash. General raw access, reset,
media changes, Abort and other cache contexts remain incomplete. Main unchanged.

Disk reset evidence: `probes/bufferreset.py` replaces the armed close with AH0D.
Reference preserves incoming carry, returns ALFF, and retains the hardware
extended code with locus1 even after Fail; the handle remains closeable. Native
initially returned private83/CF1. The bufferreset candidate preserves caller
flags, returns ALFF, leaves hardware extended state and invalidates read/FAT
selection state after the flush. Fail with incoming carry set and recovering
Retry with carry clear match focused reset records. Normal writes/fileclock,
48 system-state and BPB checks pass. Evidence:
`build/bufferreset-candidate-validation.json`; patch relative to bufferverify:
`probes/bufferreset-candidate.patch`.

Temporary directories were cleared after the environment changed. Candidates
were recovered from saved patches using `probes/replaycandidate.py`. Persistent
roots are `build/candidates/bufferverify` and `build/candidates/bufferreset`.
The former reproduces tested SHA9b1935, the latter SHA00da60, matching the earlier
focused reset reports. Each build/replay.json records patch/source/binary hashes.
The replay tool requires an empty output directory and leaves main source and
setup untouched. It builds a research image, not the finished distribution.

Buffered Abort content audit found a defect hidden by lifecycle-only checks:
close/reset parent status0200, vectors, handles and later EXEC matched, but
native flushed the dirty byte during child cleanup after the callback restored
INT13. Reference left the file unchanged. `probes/bufferabort.py` now captures
post-Abort data as well as parent state. The bufferabort candidate marks an
active data-buffer critical callback and discards that pending sector before
critical Abort enters termination cleanup. It does not change Fail or Retry.
Both close/reset Abort checks now match unchanged file hashes and lifecycle.
VERIFY transition/reclose recovery and normal writes/fileclock also pass.

Evidence: `build/bufferabort-candidate-validation.json`; patch relative to
bufferreset: `probes/bufferabort-candidate.patch`. Replay builder supports the
persistent `build/candidates/bufferabort` root. Raw disk I/O and media-change
cache semantics remain unverified; main source/setup are unchanged.

Direct block-driver read evidence: `probes/bufferraw.py` reads the selected
physical data sector through the DPB device strategy/interrupt after a dirty
byte overwrite. Reference returns original Q bytes; native initially overlaid
the cached CC byte. The probe selects driver-pointer offset18 for DOS3.x or19
for DOS4+; an initial fixed-offset fixture failure is preserved separately.
The bufferraw candidate changes block-driver reads and block write-verification
reads to fs_read_uncached. Direct reads now see media Q, while ordinary1KiB
file reads still see cached CC then Q. Writes/fileclock/diskinfo pass.
Evidence: `build/bufferraw-candidate-validation.json`; patch relative to
bufferabort: `probes/bufferraw-candidate.patch`. Raw writes and media changes
remain unverified. Main source/setup unchanged.

Raw writes with dirty file data: `probes/bufferrawwrite.py` performs block
command8 or9 (write/write-with-verify), then raw command4 and a16-byte ordinary
handle read. Injection is disabled before the raw command, so these are cache
coherence observations, not raw-error tests. Both systems return raw media R
bytes but ordinary reads return cached CC followed by Q. Later close overwrites
the raw changes with the cached sector, and final file hashes match. Both
packet modes, final FAT/source checks and one-byte final content change pass on
the bufferraw hash. See `build/bufferraw-write-validation.json`. No kernel
change was needed for those tested raw-write paths. Media changes and raw-error
handling remain unverified; direct driver access does not establish INT25/26
public-service compatibility.

Explicit commit evidence: `probes/buffercommit.py` arms a data or metadata
write fault around AH68 while retaining the handle afterward. Reference data
Fail returns6/ext83 and keeps the handle closeable; Retry flushes successfully.
Native previously refreshed metadata without flushing. The buffercommit
candidate preserves cached cluster/size during validation, invokes pending
file-clock/data flush, and maps private83 to commit API6 without releasing the
handle. Data Fail/Retry and timestamp-only metadata Fail match tested callback,
carry/error and persistence state. Successful commit AX still differs.
Normal writes/fileclock/tempfiles pass. Reports:
`build/buffercommit-candidate-validation.json`; patch relative to directorycache:
`probes/buffercommit-candidate.patch`. Abort and duplicate/clean/timestamp commit
lifecycle remain incomplete. No main promotion; integration continues on the
preceding directorycache hash.

Commit Abort on the buffercommit hash passes parent status/vector/handle/later
EXEC checks and leaves original data unchanged
(`build/blockabort-write-bufferedcommit.json`). Timestamp lifecycle probing
then found a separate defect: commit cleared pending automatic timestamp state
for a single handle, while reference still stamps its later close. Duplicated
handles already retained pending state. The commitclock candidate restores the
automatic timestamp/attribute bits after successful commit; explicit-time pending
bits retain the existing flush behavior. `probes/commitclock.py` compares all
six timestamp snapshots for single/duplicate automatic and explicit timestamp
cases. All four profiles match; fileclock/aliasclock/writes pass. Evidence:
`build/commitclock-candidate-validation.json`; patch relative to buffercommit:
`probes/commitclock-candidate.patch`. Fault/Abort rechecks on this latest hash
remain pending. Full integration is still running on the directorycache
predecessor, and main source/setup are unchanged.
