# Deferred truncation and critical SFT state

`probes/truncatefault.py` changes the targeted write probe into AH40/CX0 at
position0 and retains the fault through close. It records callback AX/DI
sequence and public-SFT allocation/size snapshots. Correct fields are cluster11
and size17 within the SFT; DOS3/4+ record strides are53/59. Earlier diagnostic
field/encoded-insertion attempts are excluded from corrected SFT evidence.
API/callback ordering captured before those additions remains separately valid.

Reference accepts truncation without writing, returns0/CF0 and exposes cached
cluster0/size0. With all writes failing, close invokes two AX1B00 callbacks and
one AX1D00 callback, then returns6/ext83 and releases the handle. Root-only
failure also occurs at close. Native previously flushed during AH40, returned
an early error, and did not perform the measured close sequence. Findings:
`build/truncate-fault-findings.json`.

Recovering Retry revealed an additional defect: native private size/cluster0
were not published before INT24. The handler's nested AH59 imported stale
public4096/original cluster into private state, corrupting successful Retry's
final directory. Corrected callback-entry snapshots copy the public SFT directly
before any nested DOS call; `truncateretryentry` proves stale callback state.

The sfthandoff candidate calls sft_public_export before block INT24, preserving
registers/flags through the existing exporter. Callback and post-operation
snapshots become0/0, and recovering Retry leaves a readable zero-size file.
Read-fault, buffered commit Abort/data and normal writes/public-SFT regressions
pass. Evidence: `build/sfthandoff-candidate-validation.json`; patch relative to
commitclean: `probes/sfthandoff-candidate.patch`.

This fixes critical reentry state, not truncation timing. Deferred FAT-cache
ownership and close's continue-after-Fail policy for each copy/directory remain
to implement. Generalize only after checking drive/media changes, aliases and
other dirty-data operations. Main source/setup remain unchanged; selected
integration remains on earlier directorycache source.


The `truncatecache` experiment defers zero-count shrink via private SFT pending
bit8, retains cached size/cluster on refresh, and adds close-time FAT publication
that continues to the second copy after a Fail. Three selected profiles match
API carry/result, callback sequence, public size/cluster, close error/release,
and final file size/readability/hash: all-write Fail, root-only Fail, recovering
Retry. See `build/truncatecache-candidate-validation.json`. Its normal
`tests/writes.py` also passed, including FAT12/16, aliases and full-disk cases.

`probes/truncatedirty.py` first buffers a byte, seeks to zero, then truncates.
The first `truncatedirty-baseline` report is excluded: a textual substitution
mistakenly changed the setup write rather than the measured operation. The
corrected baseline proves that PC DOS retains the dirty data and close attempts
its write before both FAT copies and directory. Native initially stopped after
the data failure. The first truncateclose change continued cleanup but refresh
reloaded FAT after the failed data write, discarding pending releases. The
ordered variant flushes pending FAT before that refresh; all four callbacks
and close error/release now match the reference. Main source/setup remain
unchanged. Drive ownership, reset/media transitions and additional truncation
cases still require investigation; this is not an integrated compatibility claim.


`probes/truncatereset.py` captures AH0D AX/carry, callback count and extended
state before close. On the ordered predecessor, no callback occurred at reset;
all FAT callbacks happened at close. Reference reset flushes both FAT copies,
returns0DFF with incoming carry unchanged, and retains hardware error19,
class7/action11/locus1 after Fail or recovered Retry. Directory publication
remains at close. `truncatereset` adds pending FAT flush after data flush in
`fs_reset`, using the continue-after-Fail per-copy routine. Fail with carry0,
Fail with carry1, and recovered Retry now match these reset invariants. On the
Retry profile, successful close extended locus remains1 natively versus2 on
reference; do not treat the complete result record as equivalent. BIOS retry
counts and preexisting error state also differ. Replay reconstructs candidate
31ef8f2644211acfc7f6a8f6893cf48010b4ecde22833c5fbe14a6059346123c.


`probes/truncatecommit.py` performs zero truncate then AH68, with the write
fault armed at commit. Fail and recovered Retry match selected callback/API,
public SFT and final file invariants; a subsequent actual close succeeds on the
retained handle. See `build/truncatecommit-validation.json`.

`probes/truncatedrive.py` supplies an independently writable blank B image,
queries its free space after zero truncation on A, and verifies B is unchanged.
The reset-named result fields mean B query in this derived probe. Reference
has no callbacks during B query, then two FAT callbacks and a directory callback
on close A. Native has only the directory callback: fs_select_drive has erased
file_fat_dirty and reused the shared FAT storage. This confirms pending changes
need volume ownership across switches. An eager flush on switch would alter
observed timing and is not an equivalent fix. See build/truncatedrive-findings.json.


The `floppyfatowner` candidate adds a separate4608-byte B FAT buffer and two
floppy dirty-state bytes. Before loading another volume, selection saves the
active floppy's pending flag; after geometry validation, a returning floppy
with pending changes retains its own FAT bytes rather than rereading disk.
Close selects its SFT volume before FAT publication. This preserves observed
B-query timing (no early callbacks), then matches close Fail/Retry sequences
and final file states. The dirty-data close profile still matches. Normal
writes, native A/B/C BPB/pointer checks and kernel limit checks pass. Candidate
is54624 bytes, reconstructed from saved patches; evidence is in
build/floppyfatowner-candidate-validation.json. Multiple FAT16 volume ownership,
reset of inactive dirty volumes and media identity are unresolved. This is an
incremental floppy implementation, not a complete volume-cache solution.


`truncatedrive.py --reset-after-query` captures reset after selecting B while
A retains a dirty FAT. The floppyfatowner baseline has zero callbacks at reset
versus two FAT callbacks on reference; both eventually see the same sequence
but the phase differs. `floppyfatreset` flushes the active FAT first, clears its
saved floppy pending flag, then selects and flushes each pending inactive
floppy. Reset still invalidates read selection, returns0DFF, preserves incoming
carry, and leaves hardware extended state with locus1. Fail/carry0, Fail/carry1
and recovered Retry now match reset fields and callback phases; the known
post-close Retry extended-locus difference remains. B is unchanged in these
read-only query probes. Multiple dirty volumes, reset read failures, FAT16
ownership and media replacement require additional coverage.


`probes/multifattruncate.py` independently truncates4096-byte files on A/B,
installs write-fault/critical hooks only afterward, resets, restores hooks and
closes both files. Reference Fail order follows modification order: A then B
if truncated A/B; B then A if truncated B/A. The previous active-first reset
reverses both cases. `floppyfatorder` remembers the first pending floppy and
uses that order for reset, retaining the active-volume dirty flag separately.
Both Fail orders now match four callbacks and reset extended/carry state;
recovering Retry in both orders matches a single callback and frees eight
clusters on each volume. Host allocation delta excludes the STATUS report's
own allocation; native STATUS may reuse one freed original cluster, so raw
cluster placement is not claimed equivalent. Normal write/BPB/system-state48
and kernel-limit checks pass. See build/floppyfatorder-candidate-validation.json.
Repeated redirty/eviction sequences, FAT16, reset read errors and media identity
remain outside this evidence. Main source/setup remain unchanged.


`multifattruncate.py --redirty-first` commits the first truncated file, writes
one new byte and truncates it again while the other volume remains pending.
The floppyfatorder baseline publishes partial extension data/FAT eagerly;
reset lacks a data callback and allocation delta differs. `partialextend`
buffers partial extending data and defers allocation/directory publication when
that buffer owns a size/cluster change (or allocation was already deferred).
Ordinary overwrite behavior is retained. It fixes allocation effects but reset
still flushes data before the older volume's FAT. `resetdataorder` saves pending
ownership before reset, traverses volume order without implicit cross-volume
data flushing, and flushes data when reaching its owning volume. Both redirty
orders now match the five Fail callbacks; recovering Retry/carry1 matches one
callback and frees eight clusters per volume. Ordinary reset Fail/carry1,
normal writes/BPB/system-state48 and kernel limits pass. Physical allocation
zeroing remains synchronous and has not been proven equivalent to reference;
FAT16/cache/media/reset-read/Abort and more write profiles remain. Evidence:
build/resetdataorder-candidate-validation.json. The earlier truncatereset
integration completed82 selected scripts with no changed inputs; protected
floppy remained excluded. A new frozen integration runs resetdataorder.


`multifattruncate.py --observe-extension --redirty-first` installs a pass-through
INT13 observer only during the new one-byte AH40. Resetdataorder issued one
BIOS write versus reference zero. `alloczerocache` routes eligible partial,
no-gap, VERIFY-off single-sector-cluster allocations through the existing data
cache, so zero initialization and the user byte remain cached until flush.
The allocation eligibility flag is cleared around the potentially critical
cache-prepare flush, avoiding a leftover flag if INT24 Abort bypasses return.
Both A/B redirty orders now show zero BIOS writes at extension and match the
later five-callback reset sequence, empty directory state and allocation deltas.
Normal writes/BPB/kernel-limit checks pass. Evidence:
build/alloczerocache-candidate-validation.json. Larger clusters, full-sector
allocations and directory growth retain synchronous initialization; no broad
claim about all extension/allocation timing follows. Dirty-cache eviction and
Abort during allocation need direct coverage, as do FAT16 ownership/media.


`probes/alloceviction.py` writes one dirty byte in the existing4096-byte file,
seeks4096, then attempts a one-byte allocation with BUFFERS=1 and BIOS faults.
Fail matches API5/ext83 and data-then-directory callbacks. Recovered Retry
exposed immediate AH40 extended locus1 versus native2; subsequent dirty close
must return locus2. `writelocus` counts block callbacks across a disk-write API
and normalizes successful callback-bearing writes to locus1 without replacing
the hardware error code; successful directory publication sets locus2. Retry
now matches both phases, including the previously different reset/Retry/close
case. Fail remains unchanged. `probes/allocabort.py` runs the allocation-eviction
Abort from an EXEC child; both systems return0200, restore INT24/idle state,
reclaim SFTs, EXEC a second child7, and retain unchanged4096-byte file data.
Normal writes, timestamp lifecycle and48 system-state checks pass. Evidence:
build/writelocus-candidate-validation.json.

Ignore remains a separate measured allocation-buffer policy gap: on the
alloczerocache predecessor, after accepting the data Ignore with BUFFERS=1,
reference attempts FAT publication during AH40 and returns5/ext83 on its Fail;
native accepts the byte and postpones publication until close, with an extra
data callback. Report suffix alloceviction-ignore records that disagreement.
Do not infer general eviction equivalence from the Fail/Retry/Abort checks.
