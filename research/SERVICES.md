# DOS service audit

`python3 tools/serviceaudit.py` writes `build/service-audit.json`, covering every
AH value in the current INT 21h dispatcher. Each routed entry records its handler,
source location and source hashes. An unrouted entry reaches the generic error-1
path. A route is evidence of dispatch only: it does not prove all subfunctions,
register/flag contracts, error paths or interactions. Reserved numbers are not
requirements merely because they are unrouted. No PC DOS binary implementation
or REA Evidence is inferred from this source inventory.

## Missing work identified by source inspection

- Legacy FCB file access is the next filesystem work item. Before this audit,
  only AH=29h parsing existed. [FCBIO.md](FCBIO.md) now records the shared
  open/create/close and single-record/block I/O probes. Initial exact/wildcard
  deletion has separate [FCBDELETE.md](FCBDELETE.md) probes. Initial search coverage is recorded in [FCBSEARCH.md](FCBSEARCH.md);
  full search semantics remain open. Initial rename coverage is recorded
  in [FCBRENAME.md](FCBRENAME.md); its remaining cases are also open.
- AH=03h/04h/05h and AUX/PRN device I/O are absent. AH=02h/06h/09h output
  and AH=01h/06h/07h/08h byte input now have standard-handle redirection
  probes in [CONSOLE.md](CONSOLE.md), alongside initial AH=0Ah buffered-line
  redirection and editing. Initial INT 23h Ctrl-C dispatch for AH=01h/08h and
  redirected/keyboard AH=0Ah is probed there. AH=3Fh cooked CON handle reads now
  have seven reference cases for partial lines, shared cache, Ctrl-Z EOF, and
  direct console echo. Full editor and break behavior remain open.
- AH=1Bh/1Ch drive-allocation queries have initial FAT12/16 coverage in
  [ALLOCINFO.md](ALLOCINFO.md). Block-driver requests have a tested subset, but
  INT 24h critical errors and general partitions/geometries remain open.
  Primary FAT12/16 partition mounting now has initial persistence and safety
  coverage in [PARTITIONS.md](PARTITIONS.md); type-05 logical-volume ordering,
  persistence and bounded-chain tests are in [LOGICAL.md](LOGICAL.md).
- AH=38h country information is absent. AH=2Ah..2Dh have initial calendar
  and time-query/setter probes in
  [CLOCK.md](CLOCK.md). AH=2Eh/54h now have initial flag and write probes recorded in
  [VERIFY.md](VERIFY.md), including GPLDOS read-error/mismatch fault injection.
- AH=5Ch is absent. AH=5Ah temporary creation has initial coverage in
  [TEMPFILES.md](TEMPFILES.md); AH=5Bh exclusive creation is tracked in
  [EXCLUSIVE.md](EXCLUSIVE.md). Complete creation semantics, sharing and range
  locking remain filesystem work, including cross-process tests.
- AH=4Bh routes to EXEC but load-only and overlay modes remain absent. Process
  termination callbacks and resident lifecycle still need completion.
- AH=44h CON/NUL mode query/set and raw/cooked reads have initial reference probes
  in [CONSOLE.md](CONSOLE.md). Input/output readiness now has initial CON/NUL/disk
  reference coverage there; other devices and IOCTL operations remain partial.
  AH=44h, 58h, 5Fh and similar multi-operation calls need individual subfunction
  audits; neither this inventory nor the presence of a handler proves coverage.
- DOS internal tables remain partial; SDA, buffer/FCB tables and multiplex
  services need direct structure and lifecycle validation. XMS/A20/HMA and the
  DOS-hosted toolchain build remain separate open foundation gates.

The exhaustive numeric report is deliberately separate from this prioritized
work list. This is an audit of GPLDOS source, not a complete recovered PC DOS
2000 specification. See [FOUNDATION.md](FOUNDATION.md) for subsystem gates and
[COMPAT.md](COMPAT.md) for the required Windows enhanced-mode outcome.

AH=0Eh now reports configured LASTDRIVE capacity, promoted to discovered drives,
and preserves incoming carry. Initial CONFIG.SYS grammar, inactive CDS records
and capacity/DPB coherence are tracked in [CONFIG.md](CONFIG.md). Remaining startup
directives and configuration memory allocation still need implementation.
