# FAT flush critical errors during existing-file creation

Separate fatcritical candidate adds a FAT-specific flush helper that invokes
INT24 AX1B00, retries the failed sector after Retry, or returns private83 after
Fail. file_flush_fat preserves this private error; kernel creation API errors
map it to5 while retaining extended83. Other direct FAT flush callers still use
the original path and remain incomplete. Patch relative to createorder:
`probes/fatcritical-candidate.patch`.

`probes/createfault.py --existing --fat-writes --read-sector 1` resolves the
actual FAT12 sector containing the existing file's first cluster independently
for reference and native layouts. The numerical read-sector option is inherited
fixture plumbing; fat-writes changes its BIOS hook to writes and substitutes
the actual FAT sector. Baseline fixed-sector results are excluded.

`build/fatcritical-candidate-validation.json` preserves Fail and recovering
Retry comparisons. API, callback/error/busy state match, excluding BIOS retry
counts. Retry returns handle7 and creates a zero-size file on both systems.
Fail returns API5/extended83 but file state differs: PC DOS leaves a zero-size,
zero-cluster directory entry, while native leaves the original size4096 and
eight-cluster chain. This is a genuine operation-order gap, so matching error
codes do not establish compatibility. Retained before/after images can support
further investigation; each new probe invocation overwrites those disposable
snapshot paths. Mirror, Abort, other allocation contexts and normal regressions
remain pending. Main source and setup are unchanged.

`build/fatorder-disk-inspection.json` confirms reference FAT Fail leaves a
zero-size/zero-cluster pathname while the original eight-cluster chain remains
allocated on the physical FAT; both copies agree. Native originally returned
before directory publication. The follow-up fatorder candidate remembers an
initial creation FAT critical Fail and publishes the zero-size entry before
returning API5/extended83, without freeing the first cluster afterward. Retry
continues the ordinary path. Patch: `probes/fatorder-candidate.patch`.

`build/fatorder-candidate-validation.json` verifies focused Fail/Retry API,
callback state and final file metadata plus normal writes/exclusive/fileclock.
Retained allocation/mirror checks on this exact hash, Abort and second-copy
faults remain pending. This is still isolated experimental source, not a full
allocation-cache implementation or an integrated release.

Per-copy Fail investigation on the fatorder hash is recorded in
`build/fatmirror-validation.json`. First-copy failure leaves the original chain
allocated in both mirrors, matching reference. Second-copy failure returns the
same API/callback state but allocation differs: PC DOS releases the original
first cluster and subsequently allocates it to STATUS.BIN; native leaves that
cluster unowned and allocates a former tail cluster to STATUS instead. Both
mirrors agree in each resulting disk. Raw FAT values alone can confuse probe
report allocation with leaked allocation; `fatmirror-second-ownership.json`
records STATUS ownership explicitly. Retained per-scenario images and hashes
are linked in the inspection reports. Do not treat matching zero-size directory
entries or matching mirrors as proof of allocation compatibility.

`probes/createwritefulltrace.py` extends the write-entry tracer through report
close. At marker T it disarms fault injection, while retaining INT13 logging;
the original vector is restored before the completion marker. E marks INT24.
`build/fat-full-trace-findings.json` records the decoded request sequences and
hashes. Reference post-call writes include the status directory entry, both
relevant FAT sectors and report data. Native instead allocates another cluster
and retains the original first cluster unowned. This supports a difference in
cached allocation/reclamation state after the failed second-copy flush. It does
not identify an extra pre-return FAT write: none appears between the failed
copy/callback, directory publication and T. Request-entry tracing does not
capture BIOS success results; fault records and final disk state supply that
separate evidence. No kernel change was made from this trace alone.

The separate fatcache candidate tracks completion of the primary FAT copy.
After an existing-creation mirror Fail, it finishes cached first-cluster release
and retains the allocation cache when the primary copy completed; first-copy
Fail retains the existing reload path. Focused retained-disk comparisons match
both reference cases, including the original first cluster's reuse for STATUS
and both mirror contents after report close. Normal writes/exclusive/fileclock
pass. Patch: `probes/fatcache-candidate.patch`; evidence:
`build/fatcache-candidate-validation.json`. Abort, broader dirty-cache semantics
and other failure contexts remain incomplete. No main-source promotion.

`probes/fatabort.py` targets the actual FAT12 sector containing an existing
CRFAULT.DAT's first cluster, in either copy. The original EXEC parent/child
fixture chooses Abort after a hooked FAT write, restoring its own INT13 hook
first. Both first/second-copy runs pass status0200, one-shot status retrieval,
INT24 restoration, idle flags, SFT reclamation and subsequent EXEC7. Reports:
`build/blockabort-write-fatcachefirst.json` and
`build/blockabort-write-fatcachesecond.json`. They use the fatcache kernel hash;
this focused evidence is separate from integration on the older 729885 kernel.

Reproducibility audit: `build/fatcache-replay-v2.json` records replay of all26
saved disk/attribute/creation/FAT patches from current main source, followed by
GNU as/ld compilation. Replayed kernel matches the tested fatcache binary
byte-for-byte: SHA256
6627af8a23e6dbbaaa1a42afe74760278adb0a52f657e8ab5c18ee91a0386a92.
Patch paths, hashes and strip levels are recorded in order. Earlier patches use
src/ paths (strip0); newer patches use a/src/ paths (strip1). The initial replay
used a uniform strip1 and failed; that diagnostic is preserved separately as
`build/fatcache-replay.json`. Reproduction establishes source provenance, not
broad kernel compatibility or a passing full integration suite.
