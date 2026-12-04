# Sector-cache work required by measured buffering differences

This is an implementation design, not completed kernel functionality.
Evidence: `build/buffer-capacity-findings.json` and the associated original
runtime probes. Main source and setup images have not been promoted.

## Confirmed gap

The candidate has one dirty data sector, full private FAT images and separate
metadata reads. CONFIG.SYS does not parse BUFFERS. The cache cannot represent
the reference's configuration-dependent pressure on data and metadata together.
An Ignore-only branch would preserve this structural difference.

The allocation-eviction probe first buffers a byte at offset0 in an existing
4096-byte file, seeks4096, then extends by one byte. BIOS writes fail and the
handler returns Ignore where permitted. Counters snapshot before close.
BUFFERS=1 causes data and both FAT callbacks before AH40 returns5/ext83.
BUFFERS=2,3,4 cause one data callback before successful AH40. Default configuration
causes zero writes/callbacks before successful AH40. These observations do not
establish the default buffer count or a complete replacement algorithm.

## Implementation constraints

- Parse configuration with measured ranges, defaults and malformed-line rules;
  acceptance without changing cache capacity would not implement BUFFERS.
- Reserve the pool during startup, after configuration/driver processing and
  before loading external programs. Runtime allocation cannot assume free
  memory: a COM program can own the remaining arena. Use a system-owned MCB
  rather than expanding the kernel into its reserved stack or user arena.
- Account for capacity in memory/MCB observations, device initialization and
  low-memory boots. Keep the public SFT, environment and existing FAT16 scratch
  ranges disjoint. Update memory tests only for verified intentional changes.
- Tag sectors with logical volume, media identity, LBA, dirty state, area,
  insertion/use order and pinning. Full private FAT storage alone must not own
  deferred changes: reloads must overlay pending volume-tagged FAT sectors.
- Route data, FAT and directory pressure through the same capacity model.
  Preserve separate SFT publication contracts already established for close,
  commit and truncation. Do not eagerly publish an SFT merely to allocate a
  cache slot.
- Keep cache reads visible to handle reads while raw device reads access media,
  as established by the existing raw-I/O probes. VERIFY reads remain uncached.
- Stage physical transfers in existing safe buffers or enforce segment/DMA
  boundaries for external pool entries. Preserve fs_sector while a caller is
  constructing a directory record; a cache eviction must not overwrite it.
- Carry volume geometry and FAT-mirror association into inactive-volume flushes.
  Reset/close must preserve measured copy ordering and continue-after-Fail
  behavior. Changing volume context during eviction must not recursively flush
  an unrelated younger entry.
- Make Retry repeat the failed physical request, Ignore discard only the
  measured request state, Fail retain the correct API/error phase, and Abort
  release pins/temporary allocation state before process cleanup.

## Validation before integration

Retain phase-counter probes for BUFFERS1/2/3/4/default, data-only versus all-write
faults, Fail/Retry/Ignore/Abort, both volume orders, repeated dirty/flush/redirty,
commit/close/reset and media replacement. Compare API and callback phases, not
just final callback counts. Inspect FAT mirrors, allocation deltas, directory
state, handle readability, raw-device visibility and unchanged source images.
Extend these to multiple FAT16 partitions and full-cluster allocations. Run
normal writes/FCBs/SFTs/memory/device and broader kernel regressions in a frozen
checkout. Passing a selected suite with protected-floppy excluded remains an
incomplete integration result.


## Parser and storage foundation in isolated bufferpool candidate

Original AH52 captures locate reference primary/secondary count words at list
offsets3Fh/41h (DOS7 layout). Default is15/0; primary1..99 and secondary0..8
are accepted. Invalid lines retain prior values; omitted secondary retains its
prior value. Spaces, optional equals and repeated settings were measured.
Twenty-one original/native configurations match. Native still uses a DOS3
list layout, so DOS7 offsets are not copied into its CDS storage. The checker
reads authored private symbols and makes no public buffer-chain ABI claim.

The candidate reserves (primary+secondary)*33 paragraphs with mem_alloc owner8,
after configuration/driver processing and before child loading. Each528-byte
entry has a16-byte header and512-byte payload. First/last links, MCB bounds,
owner and child nonoverlap pass. MEMORY/MEMSTRAT, normal writes and explicit
candidate kernel-limit checks pass. Evidence: build/bufferpool-candidate-validation.json.

The pool does not yet participate in cache lookup/replacement or metadata
pressure. Read-ahead is not implemented. Low-memory, maximum-combined and
heavy-driver configurations need further checks. Next connect volume-tagged
lookup and eviction while preserving observed error phases.

Verification correction: standalone tests/kernelimits.py computes its own ROOT,
so overriding boot.ROOT does not redirect it. The current candidate check used
explicit ROOT substitution. Earlier standalone invocations with only boot.ROOT
checked main for this specific script; linker assertions still ran during each
candidate build. Frozen integrations copy the test and compute the correct root.


## Pool-backed staging connected in isolated poollookup candidate

Primary entries now support logical-volume/LBA lookup, saving512-byte staged
contents, restoring them before a cached read or physical flush, and discarding
the active entry after success/Ignore/Fail/Abort. No valid entry is evicted by
these primitives: lack of a free entry returns failure for the future policy
to handle. Physical I/O continues through the original staging buffer, so
arbitrary pool placement does not introduce a BIOS DMA-boundary crossing.
Bootstrap writes before pool allocation retain the local fallback.

`probes/poollookupcheck.py` deliberately poisons the local staging byte after
storing a dirty sector, reads through DOS, poisons staging again, then closes.
Both the read byte and final disk byte remain the pool value. A and B profiles
with counts1/2/15 verify volume tags, LBA, dirty-valid flags and post-flush
invalidation. Normal writes/timestamps, Fail eviction and EXEC-child Abort
checks pass; actual candidate size is55509 bytes. Evidence:
build/poollookup-candidate-validation.json.

This connects storage without implementing configurable replacement. Only one
pending data sector is retained under the existing policy. Next preserve
multiple entries and include metadata pressure; do not claim the BUFFERS
capacity disagreement resolved by this step. Media identity and read-ahead
remain separate requirements.


## Multiple dirty data entries in isolated poolmulti candidate

Data preparation now locates existing entries, retains a different sector when
there is a free primary slot, and flushes the oldest dirty entry when full.
Entry insertion serials preserve first-dirty order for overwrites. Reads locate
any matching sector; public data flush drains selected-volume entries. The
aggregate dirty flag reflects remaining entries. Abort discards selected-volume
entries so later writes cannot resurrect them. Volume switching still drains
its data under the prior policy; inactive-volume persistence remains incomplete.

`probes/poolcapacity.py` writes three distinct partial sectors. Capacities1/2/3/15
retain1/2/3/3 dirty entries and cause2/1/0/0 writes before close. All three bytes
read correctly and final disk content/mirrors match. Pool-backed staging,
allocation-eviction Fail/Abort, normal writes/timestamps and actual kernel-limit
checks pass. Default-buffer allocation-eviction now has zero writes/callbacks
before AH40, matching reference, but final callback order still differs.
Evidence: build/poolmulti-candidate-validation.json. This is data-only capacity;
FAT/directory entries must still share the pool before CONFIG BUFFERS behavior
can be called compatible.

The earlier resetdataorder frozen integration finished82 selected scripts,
return0/changed_inputs[]. Protected floppy remained excluded. A new poolmulti
integration runs separately; main source/setup remain unchanged.
