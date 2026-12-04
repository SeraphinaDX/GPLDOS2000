# PC DOS kernel: targeted runtime-backed disassembly and decompilation

This analysis inspects the supplied IBM binary. Generated pseudocode and assembly
are research artifacts under build/pcdos-kernel-analysis, not GPL-DOS source and
not installer contents. Function names ending `candidate` are analyst labels.
The GPL-DOS implementation remains original and incomplete.

## Identity and address mapping

IBMDOS.COM is37066 bytes, SHA256
8e1283bb4421ff003a5b6097f6c3b7aa577258e7913a525b8be70acf2930bff6.
It exactly matches IBMDOS.COM in images/pcdos2000/disk01.img. IBMBIO.COM remains
unchanged, SHA256
27e9f851de09d1ec3f21dfff12675c29451fda24e6644640c965c87c622d7b6b.

probes/capturekernel.py boots a disposable reference image with BUFFERS=15,
collects actual AH35/21, AH52, AH34 and version pointers, returns from DOS, then
halts its authored probe. QMP stops the VM and saves one MiB of physical RAM.
No supplied binary or source disk image is modified. The capture manifest records
commands and hashes. Measured INT21 entry is0006:3FFE; DOS list-of-lists is
00EE:0026 and InDOS is00EE:0321. DOS reports version AX0007.

A standard COM origin0100 would be wrong. Observed kernel file offset0000 maps
to resident code offset3D60 in segment0006. The INT21 entry is file offset029E.
Runtime segment fixups differ from the file. The complete buffer code range
0006:94AA..9744, however, matches original file offsets574A..59E4 byte-for-byte.
This mapping is demonstrated for these ranges, not assumed for all boot memory.

## Tool route and limitations

REA's session diagnostics reject installed Ghidra12.2 because its adapter accepts
12.1.x. The existing Ghidra12.2 DEV build was run directly through analyzeHeadless;
no installation or MCP configuration change was made. Loader: BinaryLoader,
processor x86:LE:16:Real Mode, base0006:0000, frozen64KiB code-segment slice.
The authored Java script sets CS0006 and internal DOS DS/SS00EE and exports nine
selected routines. That SS describes the DOS-internal path, not the halted
probe's stack. It must not be assumed correct for every dispatcher path.

Generated C is decompiler output, not original source or a fully validated
translation. Register inputs remain `unaff_` variables. Carry-based returns are
not reliably represented; some Boolean branches in C are misleading. The code
also intentionally branches into alternate prefixed string-instruction forms,
producing overlapping-instruction warnings. Use assembly and runtime context
for those decisions. Ghidra's normalized segmented target labels can name the
same physical address differently; preserve segment plus offset in findings.

## Located routines

| Runtime CS:offset | Original file offset | Observed role |
| --- | --- | --- |
| 0006:3FFE | 029E | INT21 dispatcher entry |
| 0006:4C75 | 0F15 | AH0D disk reset, from measured dispatch table |
| 0006:A31D | 65BD | AH68 commit, from measured dispatch table |
| 0006:94AA | 574A | Load buffer-list head; remember traversal start |
| 0006:94C3 | 5763 | Reorder linked entry relative to list head |
| 0006:950F | 57AF | Last-buffer fast path, list lookup, victim flush/fill |
| 0006:962B | 58CB | Walk buffer list and flush eligible entries |
| 0006:966D | 590D | Check drive/dirty state, flush one buffer |
| 0006:9696 | 5936 | Write associated sector copies |

Dispatcher instructions at0006:4098..409A form BX=2*AH; 40E3 indexes the word
table at CS:3E1E and 40F0 calls its selected target. This establishes the AH0D
and AH68 entry names independently of proximity or string guesses.

## Buffer structure: assembly-supported fields

The list pointer is at DOS data00EE:006D. The frozen snapshot contains a closed
15-entry circular list. All observed offsets are multiples of532 (0214h), with
reciprocal next/previous links; entry order is not contiguous allocation order.

| Header offset | Assembly-supported use |
| --- | --- |
| 00 | Next entry offset |
| 02 | Previous entry offset |
| 04 | Logical drive; FF marks invalid/free |
| 05 | Flags;40h tested as dirty;08h changes allowed critical actions |
| 06 | Low sector word |
| 08 | High sector word |
| 0A | Sector-copy count, loaded into CL by write routine |
| 0B | Copy stride, added to sector number between requests |
| 0D | Far pointer used as ES:BP device/DPB context |
| 14 | Start of sector payload |

532-byte observed spacing agrees with20 header bytes plus512-byte sectors.
The full meaning of every flag/reserved byte remains unproven.

## Replacement and flush observations

Lookup950F first checks the last-buffer pointer against drive and both sector
words. Otherwise it walks the circular list. On a complete miss, DI returns to
the head and9696 is called before filling the victim. The successful lookup/fill
path reaches94C3, which can advance the head or unlink the selected entry and
insert it immediately before the head. This supports a recency-list mechanism;
it does not support treating first-dirty FIFO as the complete reference policy.
Some fast and caller-specific paths still need tracing before an exact LRU claim.

Flush9696 exchanges the drive/flags word with00FF, checks dirty40h, obtains the
sector number, copy count, copy stride and payload pointer, and loops over copies.
A failed request does not skip the remaining copies: DX advances by stride and
LOOP continues. DI counts successful requests; SUB DI,1 sets final carry. This
suggests a partial-copy-success distinction that the current candidate's
"any copy failed" flag does not model. That API implication requires a targeted
single-copy fault experiment before changing code.

The reset wrapper4C75 sets a mode bit, invokes962B, clears the bit, invalidates
last-buffer pointers and invokes INT2F/1120. List flush checks each entry and
walks links rather than sorting by a separately inferred modification timestamp.

## Consequences for the original implementation

Replace the data-only FIFO approximation with a shared volume/sector-tagged
recency list that can represent data, FAT and directory entries. Treat FAT copy
association as metadata on an entry instead of guessing order from separate
whole-FAT writes. Preserve tested SFT publication timing and raw/VERIFY behavior.
First verify partial-copy failures and lookup promotion with focused experiments.
Do not copy generated IBM C/assembly into GPL-DOS source or claim kernel completion.
