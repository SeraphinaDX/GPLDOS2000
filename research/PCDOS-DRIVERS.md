# PC DOS built-in driver reconstruction, first pass

This pass traces the original driver entry stubs, their relocated dispatcher,
and the block-request table. It uses the controlled boot snapshot produced by
`tools/pcdosmap.py`, and local 16-bit `objdump` decoding. These are local evidence,
not REA Evidence. No supplied binary or GPLDOS implementation was modified.
The driver branches below are decoded static control flow in the captured image;
a table entry does not prove that a particular request executed during capture.

## Exact inputs and profile

- `images/pcdos2000/disk01.img`: SHA-256
  `9024f618aafb2f72c1f972a2b27477602dc218609fafa827d36a7f39fd22c3d6`.
- `IBMBIO.COM`: 40,726 bytes; SHA-256
  `27e9f851de09d1ec3f21dfff12675c29451fda24e6644640c965c87c622d7b6b`.
  The disk-1 file and root-level file are identical.
- `build/pcdos-re/memory.bin`: initial snapshot SHA-256
  `553951834c8771633e5a95497993007cbb8fc26438889a9ffa639706eb6f769b`.
  Reruns can differ because runtime state includes time-dependent data; consult
  the adjacent `map.json` for the capture currently on disk.

QEMU PC/TCG, 16 MiB, boot A:, no C: disk, no optional CONFIG drivers, and the
original PC DOS command interpreter launching the pointer probe. This is a
minimal reference profile, not the user's installed startup configuration.

## Resident chain observed in memory

The public list of lists points to an inline NUL header at `00EE:0048`. Its
successors form the following terminated chain. Attribute values are recorded
words, not proof that every optional operation works on the emulated hardware.

| Header | Attributes | Name or unit field | Interrupt offset in header segment |
| --- | --- | --- | --- |
| `00EE:0048` | `8004` | NUL | `0DCC` |
| `0070:0023` | `8013` | CON | `05BC` |
| `0070:0035` | `8000` | AUX | `05DD` |
| `0070:0047` | `A0C0` | PRN | `05C1` |
| `0070:0059` | `8008` | CLOCK$ | `05F5` |
| `0070:006B` | `48C2` | block device, 2 units | `05FA` |
| `0070:007B` | `8000` | COM1 | `05DD` |
| `0070:008D` | `A0C0` | LPT1 | `05C8` |
| `0070:009F` | `A0C0` | LPT2 | `05CF` |
| `0070:00B8` | `A0C0` | LPT3 | `05D6` |
| `0070:00CA` | `8000` | COM2 | `05E3` |
| `0070:00DC` | `8000` | COM3 | `05E9` |
| `0070:00EE` | `8000` | COM4 | `05EF` |

The two public DPBs identify drives/units 0 and 1 and both refer to the block
header `0070:006B`. The B: DPB is not proof of mounted B: media: this capture
has no B: disk and contains initial/uncertain values for that drive.

The IBMBIO headers share strategy `0070:05B1`; its 32-byte sequence matches file
`IBMBIO.COM+0B57h`. The strategy stores BX at CS:0012 and ES at CS:0014, then
returns far. This directly identifies the shared pending request pointer.
NUL instead uses IBMDOS routines, as the parent map records.

## Why linear disassembly of the stubs is misleading

The block interrupt stub at `0070:05FA` matches `IBMBIO.COM+0BA0h`. It consists
of a near CALL to `0070:05FF`, followed by the word `0571h`. The shared wrapper
matches file `0BA5h`; it tests CS:000D and the request segment before optionally
calling a helper, then jumps far through CS:059E. In this capture the far target
is **`0226:0047`**, from bytes `47 00 26 02` at physical `0C9Eh`.

Other device stubs use the same CALL-plus-inline-descriptor arrangement. A
linear decoder interprets the descriptor bytes as IN, STI, or arithmetic
instructions; that output must not be mistaken for the actual stub control flow.

The relocated dispatcher at `0226:0047` has a unique 32-byte match at file
`IBMBIO.COM+29CDh`. It:

1. Saves SI, AX, CX, DX, DI, BP, DS, ES and BX. BP then addresses this frame.
2. Reads the near CALL's return IP at `[BP+12h]` into SI. It loads DS from
   CS:0030; that word is `0070h` in this snapshot.
3. Executes `LES SI,[SI]` to load the inline table selector and a metadata word.
   ES is immediately consumed as a number and split into globals DS:0021 and
   DS:041C, then replaced with the actual request segment. It is not a callable
   far pointer. Some short stubs need only the selector; their following bytes
   are incidental metadata for paths that do not use it.
4. Loads the request through DS:0012, obtaining unit/media/count/start from
   packet offsets 1, 0Dh, 12h and 14h. For block requests with start FFFFh it
   also consumes the extended starting-sector fields at 1Ah/1Ch.
5. Reads command byte at packet+2, rejects values at or above the selector's
   count byte, and invokes the selected near handler through
   `CS:[selector + 1 + 2*command]`. It supplies the caller buffer in ES:DI.
6. Stores AX in request status+3. On the normal no-carry return it sets AH=1.
   The unsupported-command helper constructs an error status with AH=81h.
7. Restores the saved registers, discards the stub's near-return word with two
   `INC SP` instructions, and returns far to the original caller.

This last step is why execution never falls through the inline descriptor.

## Block-request table recovered

The count at `0226:0571` is `1Ah` (26 entries). Every handler below has a unique
32-byte match in IBMBIO. Matching addresses are retained in
`build/pcdos-re/driver-map.json`; this does not assume that all file contents
share one relocation base.

| Command | Resident handler | IBMBIO file offset |
| --- | --- | --- |
| 0 | `0226:1846` | `41CC` |
| 1, Media Check | `0226:05BA` | `2F40` |
| 2, Build BPB | `0226:065E` | `2FE4` |
| 3 | `0226:0D30` | `36B6` |
| 4, read | `0226:08FC` | `3282` |
| 5 | `0226:08E2` | `3268` |
| 6, 7, 10, 11, 16, 17, 18, 20, 21, 22 | `0226:0625` | `2FAB` |
| 8, write | `0226:08EE` | `3274` |
| 9, write with verify | `0226:08E6` | `326C` |
| 12 | `0226:0CDC` | `3662` |
| 13 | `0226:08B1` | `3237` |
| 14 | `0226:08C1` | `3247` |
| 15 | `0226:08D8` | `325E` |
| 19 | `0226:0D9D` | `3723` |
| 23 | `0226:1246` | `3BCC` |
| 24 | `0226:1264` | `3BEA` |
| 25 | `0226:13B7` | `3D3D` |

The shared `0625h` routine simply clears carry and returns. Table membership
alone does not establish the intended API meaning of the unlabeled commands.

## Media Check: flags, elapsed time and BIOS discovery

At resident `05A6h` (file `2F2Ch`), a helper traverses the far-linked list at
DS:0119 and compares its record+5 with the unit in AL. The capture contains two
records, `0070:0352` and `0070:03B6`, with units 0 and 1. These are larger private
records than the public DPBs. The code returns carry when no match is found;
not every caller's handling of that case has been established.

Media Check starts with SI=1. Tests of record+23h/+24h choose a known-unchanged,
changed, or uncertain path. A changed path negates SI to FFFFh. It writes **a
word** SI at request+0Eh, so the externally relevant low byte is 01/00/FF and
the adjacent byte can also change in this original implementation.

When the private feature flag DS:0077 is zero, the path compares a last-drive
byte at DS:011E and uses a time heuristic at `062Dh` (file `2FB3h`). That helper
calls the BIOS clock via `053Ch`, subtracts a stored timestamp in record+47h/49h,
and compares against 24h (36) ticks, with a small counter capped below five.
The inferred purpose is to avoid repeated expensive media checks over short
intervals; the exact complete state machine still needs controlled runtime tests.

When DS:0077 is nonzero, `1918h` (file `429Eh`) participates. Its code can call
**INT 13h AH=16h** with the private physical drive byte at record+4. It also
consults private flags, rebuilds media information, and compares saved identifiers.
At `198Fh`, a boot extended-signature byte equal to 29h selects a comparison of
two words (four identifier bytes), producing SI=FFFFh for a mismatch. This is
stronger than merely comparing the FAT media descriptor; specific execution
of these branches is not established by the minimal snapshot.

## Build BPB and data transfers

Build BPB at `065Eh` uses the selected private record. For one record flag it
reuses existing information; otherwise it calls helpers to initialize labels,
read/recognize media and update state. The final path advances DI by six and
returns ES:DI through packet+12h/+14h. Thus its BPB is resident inside a private
drive record, rather than an alias of the caller's FAT buffer. At `0696h` it also
writes the media byte back to packet+0Dh. The label initializer uses literal
`NO NAME` and FAT12/FAT16 strings in the code segment. Legacy media-descriptor
fallback logic remains present at `06FAh..0739h`; it constructs geometry values
for particular media IDs instead of requiring a modern boot-sector BPB in all cases.

Read sets the operation byte at DS:0120 to 02h. Write sets word DS:0120 to 0003h;
write-with-verify sets it to 0103h. They converge on the same transfer path.
It checks count and media/range state, adds a private hidden-sector value,
computes sector/head/cylinder using record geometry, and eventually reaches
INT 13h at resident `0C81h` (file `3607h`). The verify path performs a BIOS
**AH=04h** verify after its write, not a driver-level byte comparison of a
read-back buffer. Retry counters and error classifications vary by branch;
`0B16h` initially loads five, with a separate two-attempt branch. Exhaustion
updates remaining count/state and maps BIOS error bits to a driver error code.
This is not yet a complete transfer/recovery specification.

## Reproducible artifacts and remaining work

`driver-seg0226.bin` is the extracted segment view. The bounded local listings
`driver-dispatch.asm`, `driver-media.asm`, `driver-rw-entries.asm`,
`driver-transfer.asm` and `driver-media-bios.asm` retain the decoded evidence.
For example:

```
objdump -D -b binary -mi8086 -Mintel --start-address=0x47 --stop-address=0xd0 build/pcdos-re/driver-seg0226.bin
```

Next evidence should instrument real Media Check/Build BPB calls on reference
PC DOS across disk changes, including timestamp and private flags, then trace
BIOS failure/retry through the kernel's critical-error caller. Optional CONFIG
installation, HMA placement, printers/serial ports, extended IOCTLs, partitions,
legacy geometries and all failure paths remain unresolved. This pass recovers
entry/dispatch architecture and selected control flow, not the complete driver.
