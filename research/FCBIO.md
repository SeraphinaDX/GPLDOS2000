# FCB file and record access

The original FCB layer now implements AH=0Fh/10h/14h/15h/16h/21h/22h/23h/24h:
open, close, sequential/random single-record access, creation, record-count query
and conversion of the sequential position to a random-record position. AH=27h/28h
now add random block access and zero-record truncation/extension. Standard
and extended FCBs are normalized before use. Names are resolved in the selected
drive's current directory. These services share the existing FAT12/16 path,
read/write, metadata, media-change and SFT code rather than maintaining a separate
filesystem implementation.

FCBs hold references to SFT entries independently of the process JFT. A private
one-entry JFT is used only while bridging to a nested handle-service invocation;
the application JFT remains unchanged. Reserved FCB bytes hold an implementation
cookie, index and generation. An owner table reclaims FCB references on normal
process termination. Generation checks reject stale closed FCB copies after a
slot is reused. These are original design choices, not a recovered PC DOS
reserved-byte format. The kernel is not generally reentrant; arbitrary recursive
DOS calls from BIOS/device hooks remain outside this validation.

The API/layout reference is Microsoft's [MS-DOS Encyclopedia, system calls](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/)
and [FCB appendix](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/appendix-g/).
Behavioral evidence comes from identical original COM probes on the supplied PC
DOS disk and GPLDOS. It is QEMU evidence, not a REA decompilation result.

## Verified subset

`make test` now builds and runs `tests/fcbio.py`. `FCBIO.COM` exercises default
128-byte records, open metadata/drive initialization, unchanged caller record
fields on open, sequential record advancement and 128-record block rollover,
random positioning without advancement, variable two-byte records, EOF and
partial-record zero padding, file-size rounding, missing-file failure, extended
FCB creation with a hidden attribute, writes and a DTA segment-wrap rejection.
It also exhausts the application's JFT with NUL handles and proves that an FCB
can still open and close. No test treats an AH dispatch route as conformance.

`FCBLIFE.COM` holds a parent FCB open while executing `FCBKID.COM` 140 times.
Each child opens another FCB and exits without closing it. The parent then reads
its original FCB successfully. Both runtimes pass, exceeding GPLDOS's 128 SFT
slots and exercising reclamation rather than merely observing a single exit.

Host-side FAT inspection verifies all 129 sequentially written 16-byte records,
the record at offset 3200, file length 3216, hidden attribute, both FAT copies,
and unchanged input-file data. A separate read-only reboot uses the same probe's
verification mode to read those records through the DOS FCB API and requires
byte-identical media after verification. Gap bytes are deliberately not compared
with PC DOS: their contents are not established by these calls.

`build/fcbio-results.json` records program/source/result hashes and console
markers. Tests use QEMU pc/TCG, 16 MiB RAM and disposable writable FAT12 boot
copies. PC DOS uses FILES=40 and FCBS=40. Supplied images remain unchanged.
The broader `make test reference-test` regression also passed after this change.

`FCBBLOCK.COM` also runs unchanged on both runtimes. It checks multi-record
reads, a padded partial last record, EOF counts, advancement of random and
sequential positions, a DTA wrap error with no room for even one record,
multi-record writes, zero-record truncation/extension and restoration of the
original public DTA. Host inspection checks the resulting 80-byte file and its
48-byte preserved prefix; the separate read-only reboot checks that prefix
through AH=27h. `FCBEDGE.COM` allocates a separate 64 KiB DTA segment and verifies that a
wrapping block request transfers the records that fit, returns AL=2 with their
count, and advances positions. A transfer ending exactly at offset 10000h also
returns AL=2 after transferring its record. This corrects the initial assumption
that every wrapping block request cancels without transferring data. The probe
also checks that a random-record high byte is ignored and retained for records
of at least 64 bytes.

The extended boundary probe also verifies AH=27h with CX=0: AL=0 and CX=0,
the random-record index and DTA bytes remain unchanged, and the sequential
position is set from the random-record index. At DTA offset FF80h with a
128-byte record, a three-byte final record is transferred and padded with 125
zero bytes, returns AL=3/CX=1 and advances the random index. A subsequent EOF
request at the same boundary returns AL=1/CX=0 without changing the buffer or
random index. Thus partial-record and EOF statuses take precedence over the
AL=2 exact-boundary status in these cases. These assertions pass unchanged on
PC DOS and GPLDOS; no kernel correction was needed. The probe runs on the same
disposable FAT12 copies and is included in the hashed result record above.
Full 64 KiB transfers, critical-error precedence at the boundary and disk-full
block operations need further oracle tests.

## Deferred FCB publication and timestamps

FCB writes now keep pending size/cluster metadata in their private SFT record
until explicit FCB close. That close writes the FCB time/date fields; process
termination releases the reference without committing pending metadata.
[FILECLOCK.md](FILECLOCK.md) documents the PC DOS comparisons, including an
unclosed created file with zero directory length and an unpublished allocation.
Caller-edited FCB time/date and size now have explicit probes, including size
zero and enlargement within an allocated cluster. Sizes exceeding the allocated
chain and broader copied FCB interactions remain open. Existing record, block and read-only reboot
regressions pass with deferred publication.

## Limits and remaining work

Initial exact/wildcard deletion now has FAT12/16 and reboot probes; see
[FCBDELETE.md](FCBDELETE.md). Initial searches and wildcard rename are
tracked in [FCBSEARCH.md](FCBSEARCH.md) and [FCBRENAME.md](FCBRENAME.md). Device
FCBs, copied/inherited FCB lifecycle, FCB-specific internal DOS tables and
exhaustion/eviction policy remain open. Read-only/hidden/system combinations,
size edits exceeding allocation, critical errors, stale-media FCBs,
disk-full record semantics and large random-record edge cases need explicit
oracle tests. Shared FAT16 handle tests do not establish FCB behavior on FAT16;
this first FCB suite mounts FAT12 only. These limitations leave the FCB and
filesystem foundation gates open.

## Kernel size and build portability

The layer pushed the kernel beyond the old 32 KiB loader limit. The original
boot loader and C89 image builder now share a 56 KiB maximum (E000h), below the
kernel stack at F000h. The kernel linker script rejects an image ending beyond
E000h; that assertion is conditional on the kernel-end symbol because the script
also links larger executable test fixtures. A negative experiment showed that
GNU ld's DEFINED condition ignored the initial local end label. Making that
label global activates the assertion. `tests/kernelimits.py` requires the real
object's global end symbol to equal the binary length and tests both the linker
and C image builder at E000h and E001h. Sector transfers remain within a
single physical 64 KiB region. Boot and fragmented FAT12 tests pass with the
larger kernel; a negative loader test rejects a directory entry claiming E001h
bytes before loading it. This remains 16-bit GNU assembly and C89 tooling; no new runtime
or host-library dependency was introduced. The DOS-hosted DJGPP build is still
unverified.
