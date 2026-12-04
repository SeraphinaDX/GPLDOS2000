# Raw I/O with open files and cached data

This follows [ABSOLUTE-DMA.md](ABSOLUTE-DMA.md). The first public-result matrix
matches on the synchronous raw-I/O candidate, but integration with the separate
write-back-cache candidate is not complete. Matching final bytes alone is not
proof of correct cache preparation.

## Independent file/data matrix

`absolutecoherence.py` seeds a512-byte B:COHER.DAT at cluster2/data sector33,
opens it read/write, and warms its first byte. Twelve profiles combine clean/
dirty handle state, a raw sector read/write, and none/commit/reset before close.
Dirty state comes from a one-byte AH40h write of X; a raw write supplies512 N
bytes. Initial content is512 O. The probe records raw return/flags/data, ordinary
reads before/after the selected action, close and final raw read. Independent
host inspection checks final file data; only sector33 and the existing
directory timestamp fields may change. Both A: and supplied media are unchanged.

All12 profiles match PC DOS and V12 for data bytes, final file hashes and carry.
Successful commit/reset/close AX values differ in some cases and are retained;
no exact equivalence of those return words is claimed.

| Initial state / raw operation | Raw buffer | Subsequent file reads | Final file first byte |
| --- | --- | --- | --- |
| clean / read |O|O|O|
| dirty X / read |X|X|X|
| clean / write N |N|N|N|
| dirty X / write N |N|N|N|

The selected post-action does not change these byte results in this matrix.
Complete records and authored source/debug bytes are under
`build/absolutecoherence/{pcdos,c348d7c81588}/`.

## BIOS phase traces distinguish cache behavior

`--trace` selects the dirty/raw-read/no-action profile. `--trace --trace-write`
selects its raw-write counterpart. The hook labels phase11 at AH40, phase12
after AH40, phase20 at each raw operation and phase21 after the initial raw
operation. It records BIOS requests and public idle InDOS before/after, and
restores the original vector before emitting results. The first exploratory
trace used a mismatched result label, so its cleanup injection did not run;
those earlier `*-trace/` outputs are not acceptance evidence. Accepted traces
are under `*-trace-v2/` and `*-trace-write-v2/` and assert idle0 before/after.

For PC DOS, the one-byte X write causes no BIOS data write at phase11. The
raw-read phase20 does physically read sector33, yet the caller receives X.
The pending X data writes at later phase21/close. Thus raw read does not simply
flush the dirty sector first, nor does it necessarily skip the physical read.
For raw write, the reference writes N at phase20 and the next ordinary file
read fetches the new disk sector; no separate X write precedes it in this
profile. V12 instead writes X synchronously at phase11. Its matching public
bytes therefore cannot establish correct behavior with deferred cache entries.

## Decompiled paths

Prior decompilation of0006:7706h is directly relevant: it walks buffer records
overlapping the requested drive/sector interval, tests flag40h, and copies their
contents into the caller buffer after the physical read. This corroborates a
dirty-buffer overlay, rather than a mandatory pre-read flush.

Direct Ghidra additionally decompiled0006:7A21h. It walks matching interval
entries, handles dirty state through9737h, writes20FFh over their drive/flags
field and removes/reorders them. This supports overlapping-cache invalidation
before raw write. Helper9737h's full role remains unverified; the observed trace
must not be generalized into every cache/error case. Nonoverlapping entries,
metadata, failed writes, aliases and multiple-volume ownership need probes.

Two initially seeded analysis names were misleading and are corrected here:
4631h (directory `absolute-write-prepare/`) is a conditional notification path,
not demonstrated data-cache flushing. 841Dh (`absolute-cache-prepare/`) builds
a device request packet, not a cache-preparation routine. Their decompilations
remain retained with those historical names; do not use names as behavior proof.
New outputs: `build/pcdos-absolute-analysis/absolute-cache-invalidate/`.

The combined implementation needs an uncached physical read followed by dirty
overlays, and selective overlapping-entry invalidation for raw writes. Calling
the buffered candidate's generic fs_read can short-circuit the physical read;
blindly flushing/discarding all cache entries would also differ from the measured
path. These requirements are established research findings, not completed code.

## Measured integration constraint

`build/candidates/absolute-cache-size-probe/` structurally combines the frozen
fatlinkdirty source with V12's raw interface and its floppy-driver policy.
Assembly succeeds, but the unchanged linker assertion rejects a57589-byte
kernel against the57344-byte (E000h) limit:245 bytes over. No image is generated
or run. This structural probe does not implement the coherence requirements;
its cached fs_read semantics are explicitly not an accepted integration.
Manifest/source hashes and linker output are in `build/size-report.json` there.

Keep the limit. Moving the development command loop to the required separately
built COMMAND.COM is an aligned way to regain kernel space, provided startup,
process ownership/depth and shell behavior are verified. Do not delete shell
features, raise the stack boundary or call the combined kernel complete merely
to pass the size gate. The diagnostic disk still needs that interpreter and
original diagnostic utilities, including FDISK and FORMAT.

Validation of this bounded research pass:
`build/absolute-coherence-validation.json`. Main kernel/setup and both source
candidates remain unchanged.

## Primary-shell combination

The generalized `research/probes/buildprimary.py` now extracts the embedded shell
from the structural size probe into `build/candidates/primary-absolute-cache`.
The combined kernel links at56,457 bytes, leaving887 bytes below the unchanged
E000h gate. Startup, four user nesting contexts, unexpected shell termination
reload, missing-shell message and core API fixtures pass. This is an isolated
candidate; no main kernel or frozen cache/raw source candidate was promoted.

All12 coherence profiles execute, but the three dirty/raw-write profiles fail
the public-byte comparison with PC DOS: raw buffer N is followed by ordinary
reads of stale X and final X. This demonstrates missing selective invalidation
of dirty overlapping cache state. Raw-read public bytes alone still do not prove
physical-read/dirty-overlay behavior. Evidence and hashes:
`build/primary-absolute-cache-validation.json`. Structural combination is not
accepted coherence integration even though it now fits and boots.

## Selective raw-write data invalidation experiment

After inspecting the retained7A21h disassembly, original implementation script
`research/probes/rawcacheinvalidate.py` builds a new isolated candidate at
`build/candidates/primary-absolute-cache-invalidate`. Before each raw-write run,
it locates matching logical-volume/LBA entries, discards their valid/dirty state,
and recomputes the pool dirty indicator. Nonmatching entries are not visited for
invalidation. This is original cache code, not recovered vendor instructions.

The kernel is56,537 bytes,807 below E000h. All12 coherence profiles now match
reference data bytes, including all three former dirty/raw-write failures. A
phase trace of dirty/raw-write/no-action has data-sector writes only at phase20
(raw operation), none at phase11 or close; idle InDOS remains0 before/after.
Validation and hashes: `build/raw-cache-invalidate-validation.json`.

This does not establish complete coherence. Raw reads still need an uncached
physical read followed by dirty overlay. Nonoverlap survival, metadata/aliases,
failed writes and partial transfers need independent probes. The candidate and
main kernel remain separate; passing these12 final-byte profiles alone is not
acceptance for the combined kernel.

## Physical-read dirty-overlay experiment

`research/probes/rawcacheoverlay.py` builds the next isolated candidate at
`build/candidates/primary-absolute-cache-overlay`. Its original code calls the
uncached physical read first and, on success, copies only matching dirty data
entries over the transfer destination. Both direct and staged transfer paths
use this wrapper. It preserves the existing raw buffer wrap policy. This follows
the previously recovered7706h traversal/dirty-flag/copy behavior without compiling
recovered code.

The kernel is56,673 bytes,671 below E000h. All12 coherence byte profiles match.
The dirty/raw-read trace physically reads data sector33 at phase20, returns X,
and writes dirty X only at later close phase21. No data write precedes the raw
operation, and idle InDOS is0 before/after. Eight DMA profiles match reference
buffer windows, media, stack results and returned flags; BIOS address/register
trace differences are retained, not declared identical.

The strict13-edge comparator fails in four cases on saved FLAGS515 versus519
(parity bit only). All other non-FLAGS fields and returned carry match. The
probe seeds carry with STC but leaves parity from an earlier ADD of the allocated
process segment; the larger kernel changes that segment. Keep the failure in
the evidence and seed input FLAGS before claiming exact stack-FLAGS equivalence.
No kernel flag fix is justified by this uncontrolled-input comparison.

Evidence and limitations: `build/raw-cache-overlay-validation.json`. Nonoverlap,
metadata/aliases, multisector dirty overlays and failed/partial transfers remain
unverified. The candidate is not promoted.

## Controlled FLAGS and adjacent-sector preservation

`absoluteedges.py --seed-flags` explicitly loads FLAGS0203h immediately before
INT25/26; output filenames use `-flags0203` to preserve earlier evidence. Fresh
PC DOS and overlay-candidate runs now pass the unchanged strict13-profile
comparator, including saved stack FLAGS. This resolves the four previous parity
differences as uncontrolled inputs rather than evidence for a kernel flag fix.
Other returned flag differences remain recorded by the comparator.

`rawcachenonoverlap.py` separately dirties COHER.DAT at sector33, raw-writes N to
adjacent sector34, reads the still-open file and closes it. PC DOS and the overlay
candidate retain X in ordinary reads and persist X at close; sector34 retains N.
Host checks permit only these two data sectors and the file timestamp to change.
This supplies one independent nonoverlap case, not proof for all intervals,
metadata, aliases or volumes. Validation hashes and exact scope:
`build/raw-cache-seeded-nonoverlap-validation.json`.

## Two-sector interval with a third dirty neighbor

`research/probes/rawcachemulti.py` opens three512-byte files at adjacent FAT12
B: data sectors33,34,35 and dirties their first bytes to A,B,C while retaining
all three handles. It issues a two-sector classic or packet raw read/write over
sectors33..34, reads through each file handle and closes all three. PC DOS and
the overlay candidate pass all four profiles (eight runtime executions).

Raw reads return A,B from the dirty overlays. Raw writes replace both sectors
with N and subsequent file reads return N,N. The third file retains dirty C and
persists it on close in both cases. Host checks require exact file contents and
allow only those three data sectors and their directory timestamps to change.
Probe hashes are identical across runtimes for each profile. This tests matching
multiple entries and retaining one nonoverlapping entry; it does not establish
metadata/volume isolation or failed/partial-transfer coherence. Evidence:
`build/raw-cache-multi-validation.json` and the candidate's
`build/raw-cache-multi.json`. The main kernel remains unchanged.

## Same-LBA isolation between A: and B:

`research/probes/rawcachevolumes.py` dirties a B: file at sector2878, then reads
or writes A: sector2878 through the classic raw interface. A: contains a seeded
R marker in a verified free cluster. Both PC DOS and the overlay candidate read
R from A: without overlaying B:'s dirty X; raw-writing N to A: leaves B:'s X
available through ordinary reads and persistent after close. Host checks require
exact permitted changes on both disposable floppies. The four runtime cases use
identical probe bytes per comparison. Close AX values differ and are retained;
only the named data/error/carry observations are compared.

This tests distinct FAT12 logical volumes at the same sector number, not aliases,
metadata, packet I/O or all volume layouts. Evidence:
`build/raw-cache-volumes-validation.json`. The candidate remains unpromoted.

## Dirty data after persistent BIOS04 failure

`research/probes/rawcachefailure.py` hooks BIOS reads or writes of B: sector33
and persistently returns status04. It restores the vector before ordinary file
reads and close. Four clean/dirty read/write profiles run on PC DOS and the
candidate with identical probe bytes. Both make five failed requests and return
AX0408h with carry set. A failed dirty raw read retains X for ordinary reads and
close; the failed raw buffer remains N. A failed dirty raw write discards X:
subsequent file reads and final media contain original O. This supports the
candidate's pre-write invalidation even when the physical write fails.

Complete final-file hashes, selected data/error/carry fields and allowed media
changes match. Successful close/final-read AX values differ and are preserved;
there is no full-register compatibility claim. Evidence:
`build/raw-cache-failure-validation.json`. This is one-sector classic BIOS04,
not partial-transfer, metadata or all-status coherence proof.

## Failed two-sector requests with optional partial progress

`research/probes/rawcachepartial.py` reuses the three-dirty-file fixture, hooks
raw requests spanning sectors33..34, and returns persistent BIOS04. One mode
rejects without data transfer; the other chains a one-sector transfer to the
original BIOS before rejecting the two-sector request. The hook is removed
before ordinary file reads and close. Four profiles run on each runtime with
identical probe bytes; five failures and AX0408h/carry set match.

Failed raw reads leave either N,N or physically read O,N in the raw buffer,
without applying dirty A,B overlays. Ordinary reads/close retain A,B,C. Failed
raw writes invalidate both requested dirty entries even if only the first sector
physically transfers: ordinary reads/close yield O,O,C without progress, or
N,O,C with progress. The third nonoverlapping dirty entry survives. Exact final
file contents and permitted disk changes pass. These observations match PC DOS
and support skipping overlay on read failure and invalidating the requested
write interval before transfer.

Evidence: `build/raw-cache-partial-validation.json`. This is one contiguous
FAT12 classic interval, not all packet, track-boundary, metadata or failure
statuses. The candidate remains isolated and the main kernel unchanged.

## Clean root-directory attribute visibility

`research/probes/rawcacheroot.py` first queries ROOT.DAT attributes through
AH4300, raw-reads B: root sector19, sets that entry's hidden attribute and
raw-writes the sector. AH4300 immediately reports22h instead of20h, and repeats
22h after AH0D reset. Classic and packet cases pass on PC DOS and the candidate
with identical probe bytes. Host checks require exactly the single attribute byte
to change; all other A:/B: bytes and source media remain unchanged.

This verifies clean root-entry cache invalidation, not dirty metadata, FAT,
FSInfo or directory-growth coherence. Evidence:
`build/raw-cache-root-validation.json`. The kernel remains unpromoted.

## Raw FAT12 link visibility on reopen

`research/probes/rawcachefat.py` first reads the second cluster of CHAIN.DAT
(chain2->5), then changes cluster2's FAT12 link to8 through raw writes of FAT
sectors1 and10. A donor cluster8 contains C. Reopening/seeking the file immediately
and after AH0D reset yields B,C,C on both PC DOS and the candidate with identical
probe bytes. Host checks require only the intended FAT entry byte in each copy
to change; all other A:/B: bytes and source media remain unchanged.

The intentionally remapped chain exists only on disposable test media. This tests
raw FAT visibility after clean file reads, not dirty allocation/FAT16/alias or
repair semantics. Evidence: `build/raw-cache-fat-validation.json`. The candidate
remains unpromoted pending dirty metadata and broader integration validation.

## Reproducible combination and broad regression gate

`research/probes/combinedshellcache-candidate.patch` retains the combined original
implementation changes relative to main `src`. Replaying with
`python3 research/probes/replayabsolute.py NEW_DIRECTORY research/probes/combinedshellcache-candidate.patch`
rebuilds a byte-identical e88069abbe2a kernel (56,673 bytes); this removes dependence
on only the historical build-directory source copies. It does not promote main.

The regression runner now accepts `--candidate PATH`. Core API fixtures and the
existing searches, writes and renames suites pass on this combined candidate.
The existing floppywrites suite fails its first protected-A: case: WPROTECT
expects AH40 to fail immediately, but buffered AH40 succeeds and close raises
INT24. This is retained as a failed gate, not counted as a pass. Investigate the
PC DOS buffered write-protection oracle before changing either the kernel or
assertion. Evidence: `build/combined-regression-validation.json`. Dirty metadata
and broader compatibility remain unfinished.

## Buffered write-protection oracle

`research/probes/cachewriteprotect.py` opens an existing B: file on a QEMU
readonly floppy, installs an INT24 handler returning Fail, writes one byte,
seeks/reads that byte and closes. Both PC DOS and the candidate return write
AX1/carry clear without a callback, read back X from the dirty buffer, then return
close AX0006/carry set. Both disks and source media remain byte-identical. The
probe stops after reporting close, so it makes no process-exit cleanup claim.

This shows the older WPROTECT requirement for immediate AH40 failure is not a
PC DOS buffered-write oracle; retain it for the synchronous implementation rather
than changing buffered code merely to satisfy it. There is a real unresolved
callback-count difference: PC DOS invokes INT24 twice during close, the candidate
once. Trace and review/decompile the close failure paths before changing code or
counting the buffered regression gate as passed. Evidence:
`build/cache-writeprotect-validation.json`.

### Close-time BIOS and critical-error trace

`cachewriteprotect.py --trace` logs BIOS requests and incoming INT24 AX/DI/BP/SI.
PC DOS issues five writes to data sector33, raises INT24, then issues five writes
to root sector19 and raises INT24 again. The candidate issues one data-sector
write and one callback, with no root write. Thus the two reference callbacks
represent separate data/directory attempts, not a repeated callback for one
physical operation. The candidate also differs in BIOS retries on this buffered
path (separate from the validated raw-I/O retry policy).

Evidence: `build/cache-writeprotect-trace-validation.json`. This identifies the
next implementation boundary; inspect/decompile the original close failure path
before changing original clone code. No close fix or gate pass is claimed.

### Close decompilation follow-up

Direct Ghidra12.2 exports the AH3E entry and targeted close helpers under
`build/pcdos-close-analysis/`; all pseudocode remains research material. The
entry at CS0006:A2EA calls handle resolution and reaches the SFT close path.
Byte-checked helper6C70 accesses SFT flags and subsequently updates directory
start cluster, size and time/date fields at6CEF..6D0B, marks dirty state and
enters buffer write machinery. The exact error aggregation and shared tails
remain partially decoded; runtime data/directory ordering is stronger evidence
than inferred pseudocode return types.

A misaligned seed6CD0 is explicitly excluded in the manifest. Ghidra rendered a
near call as normalized0000:6CD0; its correct CS0006-relative offset is6C70
(subtract60h). Corrected exports and original byte checks cover A2EA..A31C and
6C70..6D78 against IBMDOS file origin3D60h. The helper6D6C is SFT last-reference
bookkeeping, not a demonstrated flush routine despite its historical analysis
label. Both naming/boundary limitations are retained. No clone code changed.

## Original close continuation correction

After the targeted decompilation and byte checks above,
`research/probes/cacheclosecontinue.py` builds a separate
`build/candidates/primary-cache-close-continue` experiment. It removes the
truncation-only restriction on continuing metadata publication after cached-data
flush failure. The existing failed-close indicator retains failure if the later
metadata attempt succeeds. Main sources and earlier candidates remain unchanged.

The protected-media oracle now exactly matches its nine recorded write/read/close
words, including two INT24 callbacks. Callback AX/DI pairs match data3F01h/0 and
directory1D01h/0 in order. Candidate BIOS writes occur to both data/root sectors;
its buffered retry count remains one per sector versus five in PC DOS. Core API
fixtures pass; successful write/rename regression evidence is recorded separately.
This correction does not claim general error aggregation, all callback actions or
process-exit cleanup compatibility, and is not promoted.

## Buffered CHS retry correction

After reviewing saved BIOS transfer decompilation and the protected-media trace,
`research/probes/cachebufferretry.py` builds the separate
`primary-cache-buffer-retry` candidate. It uses five buffered CHS attempts and
keeps raw03h/80h early-error rules gated by absolute_io_policy. The protected
profile now matches five writes to sector33 followed by five to sector19, both
INT24 AX/DI pairs, and all nine write/read/close result words. All18 seeded raw
error records match PC DOS exactly, including retry counts and extended state.
An initial invocation omitted the precise `--seed-error` switch; its unseeded
results are retained separately and not substituted for seeded validation.

The kernel is56,653 bytes. Broader buffered BIOS statuses, process cleanup,
writable recovery and dirty metadata still require checks. Evidence:
`build/cache-buffer-retry-validation.json`. No main source promotion occurred.

## Buffered BIOS failure matrix and timeout correction

`research/probes/cachebuffererrors.py` injects persistent BIOS04h,10h,20h,80h for
writes of the dirty data/root sectors and returns Fail from INT24. PC DOS makes
five attempts per sector for04/10/20, but one for80. The first buffered-retry
candidate incorrectly made five80 attempts; those failed-comparison results are
retained in its build directory.

`cachetimeoutretry.py` builds `primary-cache-timeout-retry` with the timeout80
exit applied to both buffered and raw requests, retaining raw03 early exit.
All eleven recorded words match PC DOS for all four profiles, including data/root
attempt counts, callback counts and close error. All18 seeded raw-error records
still match exactly. Each probe stops after close; exit cleanup, recovery and
other INT24 actions are not established. Evidence:
`build/cache-timeout-retry-validation.json`. No main source promotion occurred.

## Failed-close cleanup and later writable recovery

`research/probes/cachecloserecovery.py` injects write-protection status03 for
writes of the dirty data/root sectors, returns Fail from INT24, then disables
the fault after close. Both PC DOS and `primary-cache-timeout-retry` release the
failed-close handle: subsequent AH3F returns6/carry set. A fresh open reads O,
not abandoned dirty X, then a new write of Y closes successfully. Both programs
terminate and their parents execute a completion marker.

All twelve recorded words and probe hashes match. Host checks require the final
file to contain Y followed by511 original O bytes; only that data sector and
its timestamp may change. Source media and the boot disk stay unchanged. This
covers one existing-file FAT12 injected03 scenario, not every process-exit or
critical-error action. Evidence: `build/cache-close-recovery-validation.json`.
Dirty metadata and broader integrated regression still precede promotion.

## DOS attribute update followed by raw overwrite

`rawcachedirtyroot.py` explores AH4301 followed by raw root-sector read/write.
Both runtimes first query20h, set hidden through DOS, raw-read22h, raw-clear hidden,
and query20h immediately and after reset. Classic/packet cases pass; final media
returns byte-for-byte to its initial state. BIOS phase traces show a root write
inside AH4301 (phase11), then the raw overwrite (phase12) on both runtimes.

Consequently this probe, despite its exploratory dirty-root filename, does not
establish pending dirty metadata after AH4301 returns. It verifies the measured
metadata-update/raw-overwrite sequence only. Evidence:
`build/raw-cache-metadata-update-validation.json`. A genuinely pending metadata
state and broader integration validation still require investigation.

## Pending dirty FAT during file extension

`rawcachependingfat.py` extends an open FAT12 file512->513 bytes, then raw-reads
FAT sector1 before closing. Both PC DOS and the reconstructed integrated v2
candidate return new link3 despite a physical FAT read at phase20 and no FAT
writes during extension/raw read. Close phase21 writes FAT sectors1 and10;
post-close raw read again returns3. Classic and packet cases pass with identical
probe bytes. This establishes a genuinely pending dirty FAT overlay, unlike the
AH4301 case above.

Host checks require final file A*512+Z, link2->3, cluster3 EOF, unchanged other
FAT entries and mirrors, and restrict changes to the two packed FAT entries,
new data sector and file metadata. The candidate has an extra FAT read during
close phase21, retained in the trace; full physical-I/O equivalence is not claimed.
Evidence: `build/raw-cache-pending-fat-validation.json`. Dirty raw-FAT-write
invalidation and protected metadata operations still need investigation.

## Raw overwrite of a pending dirty FAT

`rawcacheoverwritefat.py` extends the pending-FAT fixture with a deliberate raw
link remap2->4 in both FAT copies before close, using a donor cluster on disposable
media. PC DOS preserves link4; integrated v2 incorrectly republished stale link3.
Failed-candidate observations and the assertion transcript remain retained.

After reviewing the saved invalidation decompilation and queue bookkeeping,
`cachefatretire.py` builds `integrated-cache-fat-retire`. Selective invalidation
now recomputes the selected volume's FAT-pending indicator using existing queue
logic instead of leaving a stale whole-FAT publication request. It preserves the
fallback indicator rather than blindly clearing all pending FAT work.

Classic/packet remap probes now retain link4 across close like PC DOS, while
normal pending-FAT probes retain link3 and publish correctly. Adjacent data
nonoverlap and multisector data profiles still pass. Exact file/FAT/media
constraints remain in the probes. Evidence: `build/cache-fat-retire-validation.json`.
Fallback/FAT16 and broad regression coverage remain incomplete; this new candidate
is not promoted and does not inherit a blanket pass from the earlier v2 build.

## Protected metadata operation matrix

`cacheprotectedmeta.py` runs fresh readonly FAT12 B: scenarios for timestamp,
truncate, create, mkdir, delete and rename with INT24 returning Fail. Truncate
and create exactly match recorded result/carry/callback words. Timestamp matches
deferred failure and one close callback, but successful AH5701 AX is1 in PC DOS
versus5701h in the candidate; it is retained, not silently normalized.

Three substantive gaps remain. PC DOS mkdir returns5 with one callback, delete
returns2 with three callbacks, and rename returns3 with one callback in this
fixture. The candidate returns19 with no callbacks for all three. Both disks and
source media remain unchanged in every scenario. These are failed compatibility
comparisons requiring targeted metadata-path decompilation and original fixes,
not passes inherited from the existing-file buffered gate.

Evidence and dispatcher seeds for AH39/41/56/57:
`build/cache-protected-meta-validation.json`. Observation stops after operation
or close; no program-exit cleanup claim. The candidate remains unpromoted.

### Metadata mutation decompilation-first continuation

Direct Ghidra exports AH39 at5F43, AH41 atABC8 and AH56 atABEA, plus workers6E10,
AD0A,624F and6439, under `build/pcdos-metadata-error-{analysis,helpers}`. First16
bytes at all seven entries match original IBMDOS bytes using origin3D60h. The
manifest binds the frozen capture, script, logs and exports. Normalized near-call
targets are converted back to CS0006-relative seeds by subtracting60h.

Mkdir dispatch loads SI6E10 and calls it indirectly; that worker includes an
explicit AX5/carry-set return at6E1B. Delete and rename enter distinct mutation
workers, not one common direct write-protect return. Their mutation/error/callback
graphs still need instruction and runtime trace follow-up. Pseudocode carry and
function-boundary limitations remain; no recovered code enters the clone.
Evidence: `build/pcdos-metadata-error-manifest.json`. No clone source changed in
this pass and protected metadata gaps remain open.

### Protected mutation BIOS/callback ordering

`cacheprotectedmeta.py --trace` records BIOS requests and incoming INT24 AX/DI.
PC DOS mkdir first attempts root sector19 five times and offers1D01h/0; the
candidate first attempts new-directory data sector34 five times without a
callback. Thus mkdir needs publication-order investigation, not just a callback
around the existing first write.

PC DOS delete attempts FAT sectors1 and10, five requests each and one1B01h/0
callback per copy, then root19 with1D01h/0. The candidate starts with root19 and
returns directly. Rename already has matching root19 physical attempts but lacks
the reference1D01h/0 callback. This makes rename the bounded first correction;
mkdir/delete require distinct mutation-order work. Evidence:
`build/cache-protected-meta-trace-validation.json`. No clone code changed and no
compatibility gate was marked passed by this investigation.

## Original rename metadata critical handling

After saved rename decompilation and protected-write tracing,
`cacherenamecritical.py` builds `integrated-rename-critical`. Staged rename writes
now invoke the existing metadata critical handler, repeat the write on Retry and
return measured rename error3 on Fail. Rename source removal/rollback uses a
separate original helper so delete behavior is not silently changed.

Protected same-directory rename now matches error3, one1D01h/0 callback and five
BIOS attempts. `cacheprotectedmeta.py --trace --case=rename --retry-once` matches
two callbacks and ten attempts after Retry then Fail. Both probes preserve all
disks. Normal file and directory rename suites pass. Evidence:
`build/rename-critical-validation.json`.

Protected cross-directory partial failure/rollback, mkdir/delete write ordering,
timestamp successAX and broader regression remain open. The candidate is not
promoted and existing unrelated metadata failures are retained in the matrix.

## Successful mkdir publication order

`cachemkdirorder.py` traces successful root mkdir with an existing file occupying
cluster2. Both runtimes return success/no callbacks and create directory cluster3
with correct FAT EOF, dot/self3 and dotdot/root0. Existing file data is unchanged;
host changes are restricted to the allocated packed FAT entry, new directory
sector and parent entry.

PC DOS physical writes are19,1,10,34,19: parent directory, the two FAT copies,
new directory data, parent directory again. The candidate writes34,1..18,19:
new directory data first, every FAT sector, then parent. This independently
corroborates the protected-case ordering mismatch; matching final bytes do not
establish matching failure behavior. Capture the first parent-entry payload
before implementing a guessed placeholder. Evidence:
`build/mkdir-order-validation.json`. No clone code changed in this investigation.

### Mkdir parent-entry payload capture

`cachemkdirorder.py --payload` captures the first two root entries from the BIOS
write buffer. PC DOS writes NEWDIR with attribute10h, nonzero FAT time/date,
cluster0 and size0. Its second parent write preserves all these fields and changes
only cluster0->3. The candidate writes only the final cluster3 entry, with zero
time/date. This supplies concrete placeholder contents and exposes missing mkdir
timestamps; a zero-filled guessed placeholder would be incorrect.

The register-preserving logger leaves final-state assertions intact. Evidence:
`build/mkdir-payload-validation.json`. This covers one successful root FAT12
mkdir, not failure-stage placeholder cleanup or all directory layouts. The
original correction remains to be implemented; main source is unchanged.

## Original mkdir publication correction

Using the recorded payload and saved mkdir decompilation,
`cachemkdirpublish.py` builds `integrated-mkdir-publish`. It writes a timestamped
cluster0 parent entry, publishes queued FAT allocation (retaining the full-FAT
fallback), initializes directory data and updates the existing parent cluster.
Metadata writes use Retry/Fail callbacks and measured mkdir error5.

Successful physical write LBAs now match19,1,10,34,19. The initial/final parent
entries preserve their timestamp and transition cluster0->3. Protected initial
Fail and Retry-then-Fail match PC DOS result/callback words and1D01h/0 callbacks.
FAT12/16 directory growth/removal and directory rename suites pass. The kernel
is56,854 bytes,490 below E000h. SuccessAX differs and is retained; no general
register equivalence is claimed.

Later FAT/data/final-parent failure cleanup, fallback behavior and delete
ordering remain open, requiring fault probes before promotion. Evidence:
`build/mkdir-publish-validation.json`. Earlier candidates and main source remain
unchanged; broad earlier passes are not blanket acceptance of this new build.

## Later mkdir failures and retained publication

`cachemkdirfailure.py` injects persistent BIOS03 at FAT1, FAT2, new directory data
or final parent write while INT24 returns Fail. PC DOS continues later stages
after FAT/data failure, retains allocation/publication remnants and returns5;
the first publication candidate stopped early with cluster0 (and FAT error83).

`cachemkdircontinue.py` builds `integrated-mkdir-continue`, retaining failure while
attempting remaining stages and returning5. It also supplies captured timestamps
to dot/dotdot. All four stage profiles match callback/result words, parent cluster
and FAT remnants. Directory payloads match outside live timestamps, with remaining
bytes verified zero. One FAT2 profile pair crossed a DOS two-second clock tick;
the raw timestamp/hash differences are retained, and each runtime's dot timestamps
match its parent. No exact cross-run time identity is claimed.

Successful mkdir ordering and FAT12/16 directory-growth/removal regression pass.
Evidence: `build/mkdir-continue-validation.json`. Later-stage Retry/Abort/fallback,
delete ordering and broad integration remain pending; the candidate is not promoted.

## Original FAT-first delete critical correction

After saved delete-worker decompilation and mutation traces,
`cachedeletecritical.py` builds `integrated-delete-critical`. It frees the chain
in memory, publishes queued dirty FAT sectors to both copies, then attempts the
directory deletion, retaining failed FAT publication while proceeding. A separate
metadata critical write helper handles Retry and measured delete Fail error2;
rename/rmdir helpers remain separate. Full-image fallback is retained but not
declared validated by the bounded cache-backed profile.

Protected Fail matches write LBAs1*5,10*5,19*5, callbacks1B01h/0,1B01h/0,1D01h/0,
and error2. Retry then Fail matches1*10,10*5,19*5 and four callbacks. The normal
rename/move/deletion/reclamation/reboot suite passes. Evidence:
`build/delete-critical-validation.json`. Independent-stage faults, FAT16/fallback
and consolidated regression still precede promotion; main source is unchanged.

## Independent delete failure stages

`cachedeletefailure.py` isolates persistent BIOS03 at primary FAT1, mirror FAT2,
or root19 while returning Fail. All three PC DOS/candidate pairs match error2,
one callback, exact directory-entry remnants, FAT-copy states and unchanged file
data. A FAT-copy failure still permits the other copy and deletion entry to be
written; a root failure leaves the original name with the chain freed, matching
the reference's measured partial state. The host permits only the two packed FAT
entries and target directory entry to change.

The first generated harness used a folder path instead of LOCK.DAT and produced
no callbacks. Those records are retained with `.invalid-target` suffix and are
excluded, not reported as failure-stage passes. Corrected evidence:
`build/delete-failure-stages-validation.json`. FAT16, one-buffer fallback and
exit/recovery remain outside this bounded result; main source is unchanged.

## FAT12 boundary and configured low-buffer deletion

`cachedeletefailure.py --boundary` places LOCK.DAT at cluster341, whose packed
FAT entry spans sectors. With BUFFERS15, all recorded fields match for independent
FAT1/FAT2/root failures. `--boundary --one-buffer` requests BUFFERS1 and exposes
three physical-remnant mismatches despite matching error/callback results.

For a FAT-copy failure, the reference can update the other byte of the cross-sector
entry while the candidate's full-copy fallback skips the copy remainder. In the
root-failure profile, the reference leaves both FAT entries allocated but the
candidate has freed them. Cache eviction/order dependence is a hypothesis to
trace, not established by these final-state records alone. Actual reference cache
allocation was not freshly measured; BUFFERS1 denotes the requested configuration.
Evidence: `build/delete-boundary-validation.json`. These are failed compatibility
cases, not waived coverage. Main kernel and supplied media remain unchanged.

### One-buffer allocation and eviction-order trace

The boundary probe's `--trace` mode logs every BIOS entry before its selective
fault decision, and reference-only code walks the saved buffer-list mapping
(AH52 data segment, far head pointer006Dh). All three reference cases measure an
actual one-node circular list, confirming BUFFERS1 is honored in this runtime.

Reference FAT1-fault writes: root19, sector2, mirror11, sector1 five times,
mirror10. FAT2-fault:19,2,11,1,10 five times. Root-fault:19 five times, with no FAT
write. The candidate instead runs its whole-FAT fallback before root publication.
This confirms eviction-dependent metadata ordering and cross-sector update order;
fixed FAT-first physical sequencing is insufficient even though it matches the
larger-buffer cases. Exact instruction-level correlation remains follow-up work.

Evidence: `build/delete-low-buffer-trace-validation.json`. The private pointer
mapping is specific to the researched PC DOS artifact, not a portable DOS ABI.
No clone code changed or compatibility gate passed in this investigation.

## Shared delete metadata replacement experiment

Inspection of saved FAT-update instructions91A4..91DB confirms the boundary path
updates the second-sector byte before reacquiring the first sector. Existing
buffer replacement/flush exports were also inspected before original changes.
`cachedeletemetadata.py` builds `integrated-delete-metadata`: deletion is staged
as dirty directory metadata, FAT preparation can evict that entry with metadata
critical classification, and delete-scoped FAT queueing handles the last sector
first. Normal buffering still flushes queued FAT metadata before the pending
root entry. Other mutation paths are not silently redirected to this experiment.

All three BUFFERS1 boundary fault profiles now match physical write order,
error/callback results, FAT-copy states and root remnants. BUFFERS15 boundary
profiles, ordinary protected delete and normal rename/delete/reclamation suite
also pass. Evidence: `build/delete-metadata-validation.json`.

This is a delete-scoped shared-cache experiment, not complete generic metadata
cache replacement. FAT16, larger chains, broader low-buffer interactions and full
regression remain pending. The kernel is57,214 bytes,130 below unchanged E000h;
space reclamation must preserve behavior. Main source remains unchanged.

## FAT16 chain across three FAT sectors

`cachedeletefat16.py` builds a disposable partitioned24MiB FAT16 C: fixture with
chain2->258->514 (three clusters spanning three FAT sectors), then deletes it
under configured BUFFERS1 and15. Both PC DOS and the shared-metadata candidate
return carry clear/no callbacks and produce identical final disk hashes. Host
checks permit exactly those three FAT entries in both copies and the root entry's
deletion byte to change; file data, other metadata and surrounding partition bytes
remain untouched.

Successful AX differs (reference2 or514 versus candidate4124h), retained rather
than claimed equivalent. This covers successful larger-chain reclamation, not
injected FAT16 failures, recovery or full low-buffer metadata compatibility.
Evidence: `build/delete-fat16-chain-validation.json`. No source promotion occurred.

## FAT16 partial failures and eviction continuation

`cachedeletefat16failure.py` injects BIOS03 at primary FAT, mirror FAT or root
writes while deleting chain2->258->514 under BUFFERS1/15. Exact whole-disk mutation
masks expose an early-exit bug in the shared metadata experiment: failed FAT
eviction stopped remaining chain edits in one-buffer cases, unlike PC DOS.
All six profiles also show reference two failed hard-disk requests versus native
one; those are separate from already measured floppy retry policies.

`cachedeleteeviction.py` builds `integrated-delete-eviction`: FAT-eviction failure
is retained while remaining edits continue, but directory-eviction failure still
stops before FAT mutation. The failure indicator survives final publication.
All six FAT16 profiles now match final disk hashes, partial FAT links, return and
callback words; FAT12 one-buffer remnant profiles still match. The physical
hard-disk attempt count remains2 versus1 and is not waived. Evidence:
`build/delete-eviction-validation.json`. Kernel57,244 bytes leaves100 below E000h;
no main promotion or full compatibility claim occurred.

## Buffered hard-disk retry decompilation and correction

Direct Ghidra exports driver0226:0B16 under `pcdos-harddisk-retry-analysis`.
Its BP5 default becomes BP2 on the private hard-disk branch except AH4 verify;
the prefix uniquely matches IBMBIO offset349Ch. The manifest retains assumed
DS0070, shared-tail/address limitations and all artifact hashes. Runtime buffered
write tests confirm two attempts for03/04/10/20/80, versus native one.

`cacheharddiskretry.py` builds `integrated-harddisk-retry`, applying two attempts
only to buffered EDD writes, retaining raw/read behavior. Six03 FAT16 stage/buffer
profiles and four additional status profiles now match all recorded words,
partial FAT/root states and whole-disk hashes. Complete BIOS reset/register/verify
behavior is not claimed. Evidence: `build/harddisk-retry-validation.json`.
Kernel57,270 bytes leaves74 below E000h. Reclamation, consolidated source replay
and broad regression precede promotion; main source remains unchanged.

## Consolidated v3 validation

The source replay candidate `integrated-v3-commandfix` builds a 57,014-byte
kernel (SHA-256 8a83b78b403442c99cd8770b277bf57cfdef79ec28936ce2d7c159d52b626edc),
leaving 330 bytes below E000h. Reclaiming unused embedded-shell data preserved
the separately built COMMAND.COM. The initial replay accidentally replaced its
newer shell I/O include; the corrected v3 patch preserves that include and
reproduces the tested kernel, command and disk image. Main source is unpromoted.

The new run matches all 13 seeded absolute-I/O edge profiles for data, media,
stack and carry. Buffered protection/retry/recovery also passes. Independently
compared fault reports match six FAT16 deletion pairs including complete disk
hashes, three one-buffer FAT12 boundary deletion pairs for recorded state, and
four mkdir pairs after excluding live FAT timestamps from parent/dot entries.
The field-level scope and input hashes are in
`build/integrated-v3-fault-comparison.json`; this comparison does not assert
complete BIOS trace or register equivalence.

The first broad run passed searches, writes, renames, directory growth and
directory renames, then exceeded the default ten-second command deadline during
floppy directory cleanup. Its failure is retained in
`build/integrated-v3-first-regression.json`. A rerun retains all assertions and
uses a sixty-second per-command deadline; writable A/B/C mutation, raw access,
reboot persistence and allocation checks pass. That test deliberately omits old
synchronous WPROTECT expectations; buffered protection has its separate gate.
Remaining lifecycle/driver/FCB suites are still being collected.

The resumed run completed successfully: ten resumed suites plus the five
completed initial suites give fifteen selected disk/lifecycle/driver/FCB suites.
The image hash is identical across both runs. The initial timeout remains
recorded; it was resolved by the explicit longer command deadline without
changing kernel or behavior assertions. See
`build/integrated-v3-regression-validation.json` and its preserved resumed report.
This is not a full applicable-test audit or a source promotion.

### Candidate regression evidence correction

The promotion audit found that primaryregression.py used runpy for suites with
no main() function. Re-executing those files reset their ROOT to the default
source tree. Thus the earlier fifteen-suite candidate claim is invalid for
driverload, driverabort, breakmode, consolebreakexit, fcbsearches and fcbrenames.
Their old pass records establish no v3 candidate coverage. They remain retained
as historical evidence rather than silently replaced.

The corrected runner imports each suite, adapts helper ROOT values, and executes
only the existing __main__ guard body for suites without main(). It also records
the candidate/kernel hash, accepts a distinct report path and explicit command
timeout, and can continue collecting failures. Fresh corrected-entry reports
are required before any promotion claim. The 83 make-test entries are inventoried
in build/integrated-v3-test-audit.json; inventory itself proves no behavior.

The five-suite corrected-entry run passed breakmode, consolebreakexit,
driverabort, fcbsearches and fcbrenames. Driverload then passed in the separate
remaining-promotion run, closing all six misattributed suite obligations with
actual candidate evidence. The remaining promotion run is still active; three
legacy suites have explicit review obligations in the audit instead of waived
assertions.

The corrected broader run exposes configfiles failing its exact PC DOS SFT
comparison: native standard CON reference words are12 versus9, AUX/PRN4 versus3,
while capacity, used-entry count, exhaustion count and reopen handle match.
The earlier checkpoint description of a capacity difference was a decoding
mistake; the discrepancy is reference counts only. Extra bootstrap handle
ownership is a hypothesis to investigate, not an accepted difference or a
reason to relax the oracle. Inspect existing startup/handle decompilation
before changing lifecycle ownership. The candidate remains unpromoted.

## v4 focused and raw/cache gates

The fresh source-replay v4 passes six focused suites: driverload, fcbio,
fcbsearches, writes, renames and floppywritable. Its separate buffered protection
gate and verifyflag oracle pass. The persistent native verification-fault probe
now covers close/error/release/recovery instead of relying on the stale
three-injection budget; see VERIFY.md for the explicit policy boundary.

Fresh v4 absolute-I/O testing matches all13 seeded edge profiles for data, media,
stack and carry. All12 raw/cache coherence data/media/profile records match
PC DOS; six returned-word differences remain recorded, so full register equality
is not claimed. Six FAT16 deletion-fault profiles match callback/return words,
partial FAT links, directory first byte, probe hash and entire disk hash.
Evidence and field-level comparison scope: build/integrated-v4-validation.json.

These gates do not establish the full83-suite promotion audit. The older v3
broad run remains active and its extra-reference failure is preserved separately
from the corrected v4. Default main source/kernel remain unchanged.

## Completed v3 audit and buffered-media test review

The corrected-entry broader v3 run terminates with64 passes and three failures:
configfiles extra standard references, protected mkdir waiting at the default
INT24 prompt, and media's synchronous protected-write expectation. This is a
failed historical gate, not permission to promote v3. The first has the v4 root
PSP fix and exact FILES/SFT validation already recorded.

mkdirs now runs its unchanged MKDTEST rejection child through an original EXEC
launcher that installs an inherited INT24 Fail handler. It retains exact child
API assertions, writable/reboot/reference checks, disk-full rejection and full
protected-disk byte equality. The original test source is preserved in
build/mkdirs-legacy-before-critical-handler.py. The v4 mkdir suite passes.

mediabuffered retains the media swap/stale-handle/CWD/invalid-BPB/recovery
protocol. Its separate fixture expects successful buffered AH40, failed AH3E
with error6 and two Fail callbacks, then invalid-handle6 without a new callback.
The old synchronous media mode remains explicit. An initial buffered run then
failed its host-UTC timestamp assumption: a diagnostic shows BIOS ticks and
DOS time around01:44 while RTC and host UTC read23:35 on both original PC DOS
and v4. This is not evidence of a clone conversion defect.

The permanent liveclock.py diagnostic retains all three clocks and probe/media
hashes. The buffered media fixture now explicitly sets DOS date/time to
2026-11-15T12:34:56 and bounds the FAT timestamp against that clock plus elapsed
runtime, retaining complete disk equality after masking only the checked time.
It passes. Initial failed reports remain retained. Evidence:
build/integrated-v3-final-audit.json, integrated-v4-mkdir-regression.json,
integrated-v4-media-seeded-regression.json and live-clock-reproduced.json.

Sixty broader current-v4 suites and nine remaining selected lifecycle/FCB
suites are running separately. Their results are required before any broader
coverage claim; the earlier v3 passes are not automatically inherited.
