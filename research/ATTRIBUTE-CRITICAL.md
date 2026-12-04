# Attribute-write critical errors

Separate candidate `/tmp/gpldos-attrcritical-candidate` extends the 729885 disk
candidate. Patch: `probes/attrcritical-candidate.patch`. No main-source or running
integration-checkout changes were made.

The attribute setter now invokes the existing metadata-write INT24 helper on
BIOS failure, retries the same sector after Retry, and on Fail invalidates the
sector cache, records extended83, then returns measured API error2. Abort uses
the shared process termination path. The change does not implement general
write buffering, allocation caching or directory-operation error routing.

`build/attrcritical-candidate-validation.json` links exact reports. Protected
read-only A: Fail matches the reference record exactly. Targeted CRC injection
at root and subdirectory entry sectors confirms one callback (AX1D00/1F00,
DI4), busy state, extended state, Fail API2, unchanged data, and attribute20 on
Fail or01 after recovering Retry. Successful Retry AX differs (native4301,
reference0000); BIOS retry counts differ. Those differences remain explicit.

`probes/attributefault.py` reuses the original block-critical guest harness and
replaces its timestamp operation with AH4301. Its inherited command-line names
and report suffixes still contain timestampset, but scenario.operation identifies
the actual setter. Sector resolution, patched probe hashes, disposable images,
source immutability and FAT checks remain in the harness. Reports additionally
capture the final directory attribute. `probes/attributeabort.py` adapts the
existing EXEC parent/child fixture to that setter. Abort status0200, one-shot
status retrieval, restored INT24, idle state, SFT reclamation and later EXEC7
match. The child restores its own INT13 hook before requesting Abort.

Normal `tests/writes.py` and `tests/fileclock.py` pass against this candidate.
Read failures and success-register behavior require follow-up before integration.

The follow-up `/tmp/gpldos-attrread-candidate` adds measured attribute lookup and
entry-sector read critical handling, distinguishes a BIOS read failure from
non-I/O error30 using a freshly cleared fs_io_status, and returns success AX0.
Patch `probes/attrread-candidate.patch` is relative to the prior attribute-write
candidate. Recovering reads change the extended locus to1; recovered writes
retain locus2. A first test caught that difference and the revised source was
rechecked. Earlier report hashes remain distinct from the follow-up hash.

`build/attrread-profiles-validation.json` verifies eight root/subdirectory
read/write Fail/Retry cases against the same kernel SHA cc5271bf430519e03dc74758a8515be8299201f48180e541ff375aa49e67d598.
API AX/carry, callback count/AX/DI, callback busy and extended state, final
extended state, unchanged file bytes and final attributes match; BIOS retry
counts are excluded and differ. Read Abort also passes the EXEC-parent lifecycle
checks (`build/blockabort-metadataread-attrread.json`). Normal writes/fileclock
pass; the boot check and further error contexts are tracked in
`build/attrread-candidate-validation.json`. Main and the frozen disk integration
checkout remain unchanged.
