# Block-read critical errors: reference/native gap

`research/probes/blockcritical.py` opens a new 4096-byte file, then hooks INT13
and INT24 before reading 1024 bytes. The host resolves the file's first data
sector in each disposable disk image and patches a private CHS selector into
the original probe. Only BIOS reads overlapping that sector fail. Metadata reads
and later report writes remain available. Reports record the source image hash,
patched probe hash and selected LBA/CHS separately for both systems.

This targeting matters: the initial exploratory all-read hook could fail FAT or
other metadata traffic, yielding different allowed-action flags and retry counts.
Those broad-hook captures do not establish a data-read contract. The current
six reports use the targeted hook and preserve the caller's initial CC-filled
buffer. The hook and INT24 vectors are restored before closing handles or writing
the report. Neither supplied binaries nor source images are changed.

For the tested data read, PC DOS supplies AX=3E00h, DI=hardware error index and
BP:SI pointing to its block device. The callback observes critical=1/InDOS=0.
The native kernel currently makes no INT24 call and returns error 30/carry set.

| Injected BIOS AH | PC DOS INT24 DI | Hardware extended AX / class / action / locus | BIOS failures before callback |
| --- | --- | --- | --- |
| 10h | 4 | 23 / 11 / 4 / 2 | 5 |
| 03h | 0 | 19 / 11 / 7 / 2 | 5 |
| 04h | 8 | 27 / 11 / 4 / 2 | 5 |
| 80h | 2 | 21 / 5 / 7 / 2 | 1 |

A Fail answer returns API error 5 and leaves extended code 83, class 13, action 4,
locus 1. Ignore on the 10h failure returns all 1024 requested bytes with carry
clear, retaining hardware extended state 23/11/4/2. Both sampled 16-byte regions
at buffer offsets 0 and 512 remain CC: acceptance does not copy stale sector data
into the caller. Retry with the hook disarmed after the first callback succeeds,
returns 1024, fills those sampled regions with file data (Q), and retains the
hardware extended state. The targeted cases invoke one callback each. They do
not establish a universal BIOS retry policy or all buffer bytes.

Reports are `build/blockcritical-3-16-0.json` (Fail),
`build/blockcritical-0-16-0.json` (Ignore),
`build/blockcritical-1-16-1.json` (recovering Retry), and Fail cases with BIOS codes
3, 4 and 128. `build/blockcritical-measurements.json` records report hashes and
assertions on the reference contract and explicit native mismatch.

Implementation must preserve API/request context: the native sector-at-a-time
reader differs from the reference's multi-sector request, so simply treating an
ignored sector as cached success would copy stale internal data and potentially
prompt again within the same accepted read. Metadata errors need separate area
flags and action policy. Writes, partial/misaligned transfers, Abort parent
cleanup, other BIOS codes, FAT16/EDD, media changes and default UI on disk errors
remain unmeasured or unimplemented. This probe is exploratory evidence, not a
passing compatibility test or a completed block-device gate.

## Experimental read candidate and later-sector limit

`research/probes/blockread-candidate.patch`, applied after the combined
system-state patch, adds an isolated data-read handler and hardware mappings for
the measured four BIOS statuses. Its first-sector Fail/Ignore/recovering Retry
and three other-status Fail cases match API results, callback AX/DI, hardware and
post-call error state, critical/InDOS flags and the two sampled buffer regions.
`build/blockread-candidate-validation.json` records those six comparisons and
explicitly excludes BIOS retry count and absolute header addresses. This remains
an experiment outside the main build.

The probe now accepts `--kernel` for a disposable kernel overlay and
`--sector-offset 1` to target the file's second logical data sector, walking its
actual cluster chain before converting to CHS. The latter reveals an unresolved
buffer mismatch for both Fail and Ignore. PC DOS's combined BIOS request fails
before either sampled region changes; the candidate has already copied the first
sector's Q bytes before the second-sector fault. API status and callback metadata
agree, but buffer side effects do not. The two `*-sector1-candidate.json` captures
preserve this failure. They must not be counted as passing compatibility cases.

The next implementation needs coherent multi-sector data request construction,
including contiguous cluster runs, track/segment limits, partial and unaligned
transfers, and context-specific retry/Ignore handling. Adding callbacks to the
existing sector loop alone does not establish the intended behavior. Public SFT
cluster-cache state after Ignore also needs measurement. Do not integrate the
experimental block patch as completed disk-error support.

## Grouped-read candidate

A subsequent isolated candidate adds `readrun.inc`. It plans physically contiguous
full-sector runs across FAT clusters, caps them at the remaining request, current
track (CHS), segment-offset limit and 127 sectors, and reads directly into the
caller. The existing buffered path handles partial edges. Retry repeats the run;
Ignore accepts that run without copying the internal sector buffer. The planner
retains the last consumed cluster/sector for continuation and public state.

Seven fault profiles pass the sampled API/callback/error/buffer comparisons:
second-sector Fail, Ignore and recovering Retry at 1024 bytes; controlled
contiguous 1536-byte Fail/Ignore; controlled fragmented 1536-byte Fail; and an
unaligned offset-one Fail. Boot/EXEC, volumes, bigvol, fcbs and fcbio also pass
against an isolated image containing this candidate. Reports and hashes are in
`build/readrun-candidate-validation.json` and `build/readrun-normal-regression.*`.
The patch applies after the preceding two candidate patches.

The probe's `--layout contiguous|fragmented` relocates only the disposable test
file, records all file-sector LBAs, and ensures both runtimes receive the same
kind of physical request boundary. This is necessary for meaningful comparisons:
the initial 1536-byte existing-layout fixture happened to be contiguous on PC DOS
and fragmented on GPLDOS. Its different earlier-buffer side effects are explained
by that layout difference, not evidence that all reads must be transactional.
Controlled fragmented files preserve the successful prefix in both systems;
controlled contiguous files leave it unchanged on the injected combined-request
failure.

The grouped candidate is not integrated. Its current cap accounts for the offset
within ES but still needs a separate physical DMA 64 KiB boundary calculation.
Boundary tests must cover non-aligned segments, partial edges and fallback buffers.
Metadata/write errors, public SFT after Ignore, Abort parent cleanup, larger and
malformed chains and remaining disk contexts still need validation or work.

## DMA boundary and Abort follow-up

The subsequent `readrun-dma-candidate.patch` caps direct requests at both the
segment-offset limit and the physical 64 KiB page boundary. If fewer than 512
bytes fit before a physical boundary, the existing buffered sector path supplies
that portion through CPU copying. The candidate is 47,877 bytes, hash
`a4f76cb6cfe05ddd7003e8c00b580dc6a984f0e6efebad960daf8ba0e1e77cdb`.

`research/probes/dmaboundary.py` constructs non-aligned segment aliases with buffer
physical low addresses 1000h, FD00h, FE00h, FF00h and FF80h. It checks all 1024
returned bytes and both adjacent guards. With BIOS calls only observed, both
systems succeed in all five cases. PC DOS submits cross-page BIOS requests in
four cases; GPLDOS submits none. Under an explicitly injected rule rejecting
those requests, PC DOS fails those four cases while the corrected native kernel
succeeds. This enforced mode is GPLDOS robustness coverage, not five passing
PC DOS compatibility comparisons. The preceding native candidate fails the four
boundary cases under the same rejection rule, confirming that the cap affects
real transfer behavior.

The corrected candidate again passes boot, volumes, bigvol, fcbs and fcbio,
three controlled disk-fault profiles, and a block-read Abort parent test.
`research/probes/blockabort.py` checks status 0200, one-shot status, INT24 vector
restoration, idle critical/InDOS bytes, SFT reclamation and a later successful
EXEC. Its child restores its own INT13 hook before returning Abort; DOS process
cleanup is not assumed to restore arbitrary vectors. The complete selected scope,
report hashes and patch sequence are in `build/readrun-dma-candidate-validation.json`.
This candidate still awaits remaining disk-context work and full regression.

## Aligned overwrite error observations

The probe's `--write` mode opens the existing test file read/write, overwrites
1024 bytes and injects a BIOS write failure covering its first data sector.
Four controlled contiguous-layout cases are recorded in
`build/blockwrite-measurements.json`. PC DOS calls INT24 once with AX=3F00h,
DI=0 for BIOS error 03h and DI=4 for 10h, with critical=1/InDOS=0. Fail returns
API error 5 and extended 83/13/4/1. CRC Ignore and recovering Retry return 1024
with carry clear and retain extended 23/11/4/2. Caller buffer samples remain CC.
The current native kernel makes no callback, returning 19 for protected-write
failure or 29 for CRC failure. These captures establish an explicit write-path
gap; they do not yet compare final disk bytes or cover metadata/allocation,
partial overwrites, verification mode or write Abort cleanup.

## Isolated write-run candidate

`research/probes/writerun-candidate.patch` extends the grouped-read DMA candidate
with a shared data-run transfer path, read/write-specific INT24 flags and direct
aligned overwrites within existing file data. Gap filling, extension, partial
edges and VERIFY retain the buffered write path, now with a data-write callback
and Retry/Ignore/Fail/Abort dispatch. Metadata/allocation errors are not yet routed.

The candidate is 48,084 bytes, hash
`de7960beaef15c5258c62e67f755e5c7b7dc8d8dd7863975394b2ec0ee3b1351`.
Eight selected fault profiles pass API/callback/error/buffer comparisons: seven
write profiles (injected BIOS03 Fail; CRC Fail/Ignore/recovering Retry; 1536-byte
second-sector CRC Fail/Ignore/recovering Retry) and one retained read profile.
BIOS retry counts and absolute device addresses are excluded, as for the earlier
candidate. The probe now captures final file hashes and changed-byte counts.
Fail and Ignore leave all 4096 original bytes unchanged. Recovering Retry writes
exactly the requested prefix (1024 or 1536 CC bytes), preserving the Q suffix.
Both runtimes' final file contents match those independently constructed hashes.

Five normal scripts pass on an isolated candidate image: boot, writes, fileclock,
fcbio and bigvol. Write Abort also passes the EXEC-parent status/vector/idle/SFT/
subsequent-EXEC checks, with the child restoring its own BIOS hook before Abort.
`build/writerun-candidate-validation.json` records scope, reports and patch base.
No main source or setup image contains this candidate yet.

This does not establish complete disk write errors. In particular, an injected
BIOS03 failure only on a data sector is not a fully read-only backend: later
metadata publication may also fail on real protected media and needs its own
critical context. Public SFT state after Ignore, verification failures, partial
requests, allocation rollback and integration regression remain open.

## Write-error precedence and close-time metadata

`--all-writes` injects failures into every A: BIOS write while the probe's hook
is installed, rather than only the test data sector. This reproduced a candidate
bug: after an unaccepted first data request chose Fail, eager metadata publication
failed too and replaced API error 5/extended 83 with error 19. The isolated
`writepriority-candidate.patch` returns the chosen failure directly when no bytes
were accepted and the FAT has no pending allocation changes. Two all-write Fail
profiles (BIOS03/10h), recovering data Retry, and normal writes/fcbio pass on this
candidate. `build/writepriority-candidate-validation.json` records the exact scope.
All-write Ignore still fails, because metadata publication remains too eager.

`--root-writes` instead fails A: root-directory writes (LBA19..32 in these standard
1.44 MiB fixtures), leaving file data writable. The reference accepts the aligned
1024-byte overwrite without a callback. With the BIOS hook restored before close,
no injected error occurs; native eager publication returns error 19 during write.
This is a publication-timing mismatch, not just a missing error-code conversion.

`--through-close` keeps the BIOS hook installed for the first close, captures that
close's API/error state, restores the hook, then attempts another close. Three
reference profiles show:

- Callback AX=1D00h/DI=0, critical=1/InDOS=0 for the root-directory BIOS03 fault.
- Fail returns close AX=6/carry set, extended 83/class13/action4/locus1.
- An Ignore return, which is not offered by AH=1Dh, has the same failure result.
- Recovering Retry closes with carry clear and retains hardware state
  19/class11/action7/locus2.
- A second close after restoring BIOS access returns AX=6/carry set in all three
  cases. The descriptor is therefore released even after the failed first close.

`build/metadata-close-findings.json` verifies these measured contracts. Candidate
metadata handling is incomplete: the normal overwrite needs pending publication
state, and close needs its own critical context/action policy and descriptor
lifecycle. Blindly routing every failed metadata write through the data callback
would use the wrong flags and return behavior. The current close path refreshes
metadata before timestamping, so deferred fields must also survive refresh and
alias/shared-SFT access; simply suppressing publication would lose state.

## Isolated deferred-overwrite close candidate

`metaclose-candidate.patch` adds pending archive-publication state for same-size,
same-cluster overwrites (excluding the separate FCB pending path). Refresh merges
the pending archive state; close publishes it with the timestamp. Growth and
allocation still use the preceding publication path. Close metadata writes use
AH=1Dh, Retry resubmits, and an unsupported Ignore becomes Fail. A critical Fail
releases the JFT/SFT reference and returns API 6 while preserving extended 83.

The candidate is 48,249 bytes, hash
`e2f44c1aeb8d536b37824d86ac4ef7a5e66705a00dc00c9f5b18c837260f3ace`.
The all-write data Ignore case now matches, including final unchanged data.
Root-directory close Fail, unsupported Ignore and recovering Retry match the
measured API carry/error state, callback state, descriptor release and final file
hashes. Successful Retry-close AX differs (native 3E01h, reference 3E05h); this is
recorded rather than counted as an equal return. Initial pre-close extended-error
state in metadata-only cases is not asserted because those probes do not seed an
identical prior error. `build/metaclose-candidate-validation.json` records scope,
reports, known difference and patch base.

Seven normal scripts pass on the isolated candidate: writes, fileclock, aliasclock,
exitclock, fcbclock, fcbio and boot. Pending archive state still needs explicit
attribute-mutation and public-SFT/alias tests. Close metadata Abort/read failures,
subdirectory flags and extension/allocation errors remain incomplete. The main
83-script full-suite pass is for the earlier integrated kernel, not this candidate.

## Cached attributes, aliases and metadata Abort

The follow-up `research/probes/archivepending.py` starts with archive clear,
overwrites existing data, and queries pathname attributes before and after
refresh and close. It also sets attributes to normal, hidden or read-only either
before closing or between two alias closes. The earlier candidate merged current
directory attributes with the pending archive bit, producing 22h/21h where PC DOS
republished the handle's cached 20h. `archivecache-candidate.patch` preserves the
complete cached SFT attributes while publication is pending instead.

All 16 profiles now match the five runtime attribute samples, final attributes
and complete file-data hashes. With an alias still open, the second close also
republishes cached 20h over an intervening attribute change. Without an alias,
a post-close attribute change persists. Fileclock, aliasclock and writes pass
on the corrected candidate. Its hash is
`a1f1054676a9c1c1b6645674f0ecd82e62f7441ff0adfb05077a8691115c08b0`.
`build/archivecache-candidate-validation.json` records these comparisons and the
four mismatches preserved in the preceding candidate's eight-profile capture.

The Abort child probe needed a harness correction: it inherited a 24-byte result
area but the expanded diagnostic samples reached beyond it into the installed
BIOS hook. Metadata close exercised those samples before the hook, causing a
reference stall with CK markers and no critical callback. That stall is not a PC
DOS lifecycle observation. The result area is now 208 bytes. Corrected read,
write and metadata-close Abort parent probes all pass on both runtimes, preserving
status 0200, one-shot status, INT24 restoration, idle flags, active-SFT counts and
subsequent EXEC. Separate archivecache-tagged reports preserve this revalidation;
the child restores its own BIOS hook before returning Abort.

Public-SFT mutation, explicit timestamp changes with pending attributes, metadata
read errors, subdirectory flags and allocation/extension contexts remain open.
The main/setup kernel remains the independently verified 83-script checkpoint.

## Explicit timestamps with pending attributes

The archive probe's `--timestamp` profile sets FAT time/date 645Ch/5822h after
the overwrite and optional attribute change, then forces refresh and closes the
original/alias handles. On PC DOS the pathname attributes remain unchanged until
close, while the explicit time/date survive close. The earlier candidate cleared
all dirty state in AH=5701h, losing the pending archive publication in all eight
profiles.

`timestampmeta-candidate.patch` separates automatic timestamp state from pending
attribute state. AH=5701h clears the former only. When close still needs to
publish attributes but no longer needs automatic stamping, it preserves the
explicit time/date from the refreshed directory record. All eight profiles now
match every attribute sample, final attributes, fixed time/date and complete data
hash. Fileclock, aliasclock, exitclock, fcbclock and writes also pass on an isolated
image. `build/timestampmeta-candidate-validation.json` records the reports, eight
preserved baseline mismatches, source patch base and selected regression scope.

The candidate is 48,271 bytes, hash
`db6e11c1d36b46c5dfc66506d7b0422de3ca87745cc7b1da237ddc4bae280cc3`.
This checks successful explicit timestamp changes, not their error/retry paths or
public-SFT writes. It is not in the main build/setup image; remaining metadata,
allocation and protected-media contexts still require implementation/validation.

## Timestamp updates are pending open-file state

The `--timestamp-set` fault profile performs AH=5701h without writing file data.
With a root-directory write fault installed, PC DOS accepts the timestamp update
without a callback. If the hook remains active, close reports the directory
critical error; otherwise close persists the chosen time/date. The earlier
candidate wrote during AH=5701h, returning error 19 at the wrong phase.

`deferredtime-candidate.patch` keeps explicit timestamps in the public SFT's live
time/date fields and marks explicit pending state separately from automatic
stamping and pending attributes. Refresh preserves that pending value; get-time
returns it. Close commits it and clears explicit pending state after success.
Automatic stamping still takes precedence after subsequent data modifications.

Three fault-phase profiles now match setter carry, callback phase/state, close
error state, descriptor release, complete file hashes and durable timestamps.
A failed close leaves the original zero timestamp; ordinary close or recovering
Retry persists 645Ch/5822h. Eight timestamp/archive/alias cases and five normal
scripts also pass. `build/deferredtime-candidate-validation.json` records scope
and excludes the still-different successful setter AX and unseeded initial
extended state. Those raw values remain recorded, not claimed equal.

The isolated candidate is 48,300 bytes, hash
`d30b78f3fc58ba486f5047386fd69cdb781f95b4dde9587cd1e5a24b8dd6f28b`.
Public timestamp mutation, metadata read/cache behavior, subdirectory flags and
allocation/protected-media paths remain open. The main kernel and setup floppy
still contain the earlier verified 83-script checkpoint.

## Live SFT timestamp cache and independent opens

`research/probes/sfttimestamp.py` locates an open file's public SFT through its
JFT index and the version-sized linked SFT list. It edits time/date to 1234h/4321h,
queries AH=5700h, performs data I/O to force refresh, and queries again. Four
profiles combine clean/written files with absent/present explicit timestamp state.
PC DOS retains the edited values in all queries. A clean direct edit alone does
not make the timestamp durable; pending explicit time does. Automatic stamping
on an ordinary written file still supersedes the edit at close.

The preceding candidate overwrote public timestamps from the directory during
ordinary refresh, causing two query mismatches. `sftcache-candidate.patch` removes
that refresh-time replacement. The open SFT remains authoritative until an
explicit update or commit. All four profiles now match.

`--reopen` adds a separate open of the same file before closing the first. Four
more profiles show that the second open retains its own initial cached zero
time/date even after the first handle commits a different timestamp. It neither
inherits the first SFT's edit nor reloads the committed directory time on query.
Its clean close also does not overwrite the newly committed timestamp. All eight
profiles match samples and final metadata/data checks on the candidate, and
fileclock/aliasclock/exitclock/fcbclock/writes pass. Raw automatic-close times are
retained for these successful captures; future formal tests should fix the clock
to avoid cross-run wall-time comparison.

`build/sftcache-candidate-validation.json` records reports, the two baseline
mismatches and selected scope. The candidate is 48,297 bytes, hash
`510f1319454f8f9d6d7856c98c9b407c3733fdd9cceb81e12c3db25d969c7e90`.
Other SFT mutation/cross-process cases and metadata read/cache errors remain open.
This candidate is still outside the main/setup kernel.

## Cached timestamp operations avoid metadata reads

The fault probe now supports `--timestamp-get` and `--root-reads`. It opens the
file normally, then injects a failure on root-directory BIOS reads only during
the timestamp operation, restoring BIOS access before close. PC DOS performs no
injected read and both AH=5700h/5701h succeed. The preceding candidate unnecessarily
called file_refresh and returned read error 30 in both cases.

`cachedtime-candidate.patch` removes that media refresh from the valid open-handle
time/date operations. They read/update the live SFT timestamp. Both fault profiles
now match carry, returned CX/DX, zero BIOS faults/callbacks and final file data and
metadata. A retained close-time root-write fault still reports the measured
AH=1Dh/API6/extended83 failure and releases the descriptor, showing that the
pending update is not silently discarded. Five timestamp/write regression scripts
pass. Successful setter AX and unseeded initial extended state are still recorded
without an equality claim.

The candidate is 48,290 bytes, hash
`0e8a20bd1522ef8333d9ab8343c24928d5fbc07bbaeb3ac3b59e72ad34d69850`.
`build/cachedtime-candidate-validation.json` records scoped checks, the two
baseline failures and source patch base. Actual close-time metadata reads,
subdirectory critical flags, allocation/extension and protected-media contexts
remain integration work. The main/setup kernel is unchanged at its 83-script
checkpoint.

## Subdirectory close area flags

The fault fixture's `--subdirectory` mode creates an original FAT12 SUB directory
in the disposable image, moves FAULT.DAT's entry into it, and supplies valid . and
.. entries. It records the file-data sectors and directory-entry sector separately.
The `--root-writes`/`--root-reads` selector in that mode targets the selected
subdirectory sector instead of the fixed root range. No source image changes.

PC DOS uses AX=1F00h for this subdirectory metadata close fault, versus 1D00h for
fixed-root metadata. The previous candidate used 1D00h for both. The
`directoryflags-candidate.patch` classifies the directory-entry LBA against the
selected volume's data start and supplies the measured area bits. Ignore remains
unsupported in both metadata contexts.

Subdirectory Fail, unsupported Ignore and recovering Retry now match callback
flags, busy state, close carry/error metadata, descriptor release and final file
hashes. A root recheck preserves 1D00h. Dirrenames and fileclock pass on the
isolated candidate. Successful Retry-close AX remains different as previously
recorded; it is not included in the equality claim. Reports, baseline mismatch,
patch base and exact scope are in `build/directoryflags-candidate-validation.json`.
The candidate is 48,298 bytes, hash
`3abf7b1823d71847aed8b56455387ab016ee44ee13d20821ba457a340f68b5cf`.

This fault fixture covers FAT12 A: and an injected BIOS03 write failure only on
the selected directory sector. FAT16/EDD faults, close-time read failures and
whole-media protection still need coverage. A close-read probe must ensure the
reference actually needs a BIOS read: dirty/pending SFT state and a cached
directory sector can otherwise turn an injected read failure into a false
comparison. Force controlled cache eviction (for example a measured low-BUFFERS
profile and a small data read before arming the directory-read hook) and record
whether the reference performs the targeted read before deriving a contract.

## Actual metadata reads at close and internal clock context

The close probe now supports `--close-only --evict-metadata --buffers 1`. The
BIOS fault hook stays disarmed until a successful one-byte data read has displaced
the directory buffer in the controlled reference profile. The probe then arms the
directory-read fault immediately before close. Both runtimes perform the targeted
BIOS read; the recorded eviction result and nonzero fault count prevent mistaking
a cached success for read-error behavior.

PC DOS supplies AX=1C00h for a root metadata read and 1E00h for a subdirectory
metadata read, DI=8 for injected BIOS04h, and critical=1/InDOS=0. Fail and
unsupported Ignore return close error 6 with extended 83 and release the handle.
Recovering Retry completes close and retains hardware state 27/class11/action4/
locus2. The preceding candidate returned read error30 without a callback and
retained the descriptor. `closeread-candidate.patch` adds directory-read context
and retry/action handling to both refresh-time and subsequent sector-read paths.

Six explicit-time root/subdirectory profiles pass on that intermediate candidate.
A data-write Retry profile revealed a further problem: automatic timestamping
called public AH=2Ch/2Ah services, changing the recovered hardware locus to1.
`internalclock-candidate.patch` shares an internal BIOS-tick conversion between
public get-time and timestamp stamping instead. Public calls still establish their
measured locus; internal stamping does not alter the application's error state.
The timestamp's date uses the same calendar snapshot rather than another public
DOS call. Nine clock/date/rollover/timestamp/write scripts pass after this change.

Eight combined read-fault profiles now pass (six explicit-time cases plus root/
subdirectory automatic-stamp recovery), as does metadata-read Abort observed by
an EXEC parent. The child restores its BIOS hook before Abort; the parent observes
0200, one-shot status, restored INT24, idle flags, stable active-SFT count and a
later successful EXEC. Successful Retry close-AX differences and unseeded initial
extended state remain outside the equality claim, while callback/error state,
release and final file hashes are checked.

`build/internalclock-candidate-validation.json` records the exact reports and
base patch. The candidate is 48,351 bytes, hash
`5598398815b2218cd7fb6157f4b43ab7a57515d9ca9f70ca3fc80eebed34936c`.
This covers FAT12 A: and controlled directory-sector faults. A generic refresh
can also fail while reading boot/FAT sectors; those require attribution to the
actual failed area rather than the intended directory LBA. FAT16/EDD, allocation,
whole-media protection and remaining BIOS statuses still need work before
integration. The main/setup kernel remains the verified 83-script checkpoint.

## Failed-sector tracking, reload context and FAT mirrors

The reset/absolute-sector probe (`--read-sector`, optional `--read-secondary`,
`--reset-before-close`) found that geometry alone does not determine the reported
area. A boot-sector read failure during metadata reload produces 1A00h (FAT
context) on PC DOS, rather than directory context or a physical boot-area guess.
A failed primary FAT sector recovers without a callback when the mirror remains
readable; failing both selected FAT copies produces one FAT-context callback.

`actualarea-candidate.patch` records the current volume-relative sector and reload
context in CHS/EDD and grouped transfers. Metadata callbacks use that context,
retaining measured root/data-directory area bits outside reload. FAT loading
tries the corresponding mirror sector before escalating. Seven scoped profiles
pass, including boot failure, primary fallback, both-copy failure/recovery and
root/subdirectory rechecks. Exact BIOS retry counts and recovery from inconsistent
mirror contents are not claimed. `build/actualarea-candidate-validation.json`
also preserves a selected-run media failure instead of treating the scope as
fully green.

The media test exposed an earlier cached-time regression: removing media refresh
from AH=5701h also removed rejection of an already marked stale handle.
`staletime-candidate.patch` restores that check without disk I/O. The test then
reached a newly interactive protected data write; the original fixture expected
legacy direct error19 and installed no INT24 handler. An isolated replacement,
`research/probes/media-critical.s`, explicitly chooses Fail, verifies one
AX=3F01h/DI=0 callback, API5 and extended83/class13/action4/locus1, and retains the
existing swap/search/CWD/persistence guards. Main test source is unchanged.

The latest 48,451-byte candidate, hash
`7298851ab1920e5aaea99c24c5c7014c9ed77ebea1ecde20fd26aa1057695818`,
passes six selected fault/cache profiles and media/bpbs/fileclock/writes/boot with
that explicit critical fixture. `build/staletime-candidate-validation.json`
records the override and reports. The preceding unhandled-prompt run is archived
as `build/staletime-legacy-fixture-failed.*`.

A separate integration checkout at `/tmp/gpldos-disk-integration` contains the
candidate source, a fresh build and the updated media probe. Its full 83-script
run is active, with frozen inputs in `build/integration-start.json` and output in
`build/integration-regression.log` under that checkout. The main source/setup
still hold the known 908441/full83 checkpoint. Further legacy hardware-error
fixtures must be updated to explicit, measured critical actions; critical handling
must not be suppressed to preserve their old error-code assumptions. Allocation,
FAT16/EDD fault coverage and remaining kernel gates are not complete.
