# PC DOS 2000 bootstrap: first reverse-engineering pass

Later evidence: [RECOVERY-STATUS.md](RECOVERY-STATUS.md) records a verified
initialization capture and supersedes the tentative kernel-entry/layout
interpretation below. In that disposable boot, 0464:0269 is an earlier BIOS
stage; the original kernel starts at 9033:B5E9, with the complete file present
unchanged at 9033:3D60. The source template and segment-pointer chain are now
captured; subsequent relocation and initialization semantics remain open.

This is local byte/disassembly evidence from the supplied artifacts, with a
small cross-check against the parent's controlled QEMU resident map. It is not
REA Evidence and is not a complete reconstruction of DOS initialization.
Vendor artifacts were read only; disassembly excerpts live under
`build/pcdos-re/boot-*` and are not original implementation source.

## Artifact identity

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| `images/pcdos2000/disk01.img` | 1,474,560 | `9024f618aafb2f72c1f972a2b27477602dc218609fafa827d36a7f39fd22c3d6` |
| Disk 1 sector zero | 512 | `eafd9d1a647f1bbaef67253da609913110f7248f5bc826947e0937eadcffeee4` |
| `IBMBIO.COM` | 40,726 | `27e9f851de09d1ec3f21dfff12675c29451fda24e6644640c965c87c622d7b6b` |
| `IBMDOS.COM` | 37,066 | `8e1283bb4421ff003a5b6097f6c3b7aa577258e7913a525b8be70acf2930bff6` |

Disk 1's first root entry is `IBMBIO  COM`, first cluster 2; the second is
`IBMDOS  COM`, first cluster 82. Their FAT12 chains are respectively 2..81
(80 clusters) and 82..154 (73 clusters), contiguous and terminated by FFFh.
The root copies and disk members match byte-for-byte in the controlled mapping.
The boot BPB has 512-byte sectors, one sector per cluster, one reserved sector,
two 9-sector FATs, 224 root entries, 2880 total sectors, 18 sectors per track,
two heads and no hidden sectors. Thus FAT 1 starts at LBA 1, root at LBA 19,
and data at LBA 33. These are parsed fields, not assumed from image length.

## Sector-zero loader

Offsets below are offsets within the 512-byte sector, not standalone COM IPs.
The sector uses absolute data addresses around 0000:7C00h.

| File offset | Decoded operation and consequence |
| --- | --- |
| `0000` | `EB 3C` skips BPB/extended BPB to `003E`. |
| `003E..006F` | Disables interrupts, installs SS=0 and SP=7C00h, copies the 11-byte INT 1Eh diskette parameter table to 0000:7C3Eh and repoints its IVT entry there. Changes table byte 9 to 0Fh and byte 4 to the BPB sectors-per-track value. This overwrites already-executed loader bytes. |
| `0070` | BIOS INT 13h with AX=0 resets the disk controller. CF failure enters the error path. |
| `0074..00BC` | Computes root LBA as hidden + reserved + FAT-count*sectors-per-FAT. Adds the rounded root-directory size to obtain data LBA. Stores temporary LBA/CHS state in reused boot-code bytes. |
| `00C1..00D5` | Reads one root-directory sector into 0000:0500h. |
| `00D7..00EB` | Compares exactly the first two 32-byte directory slots against the 11-byte names at `01E6` and `01F1`: IBMBIO and IBMDOS. It does not search the whole root directory. |
| `0105..013C` | Converts the first slot's cluster to a data LBA and reads **exactly three consecutive sectors** into 0000:0700h, 0900h and 0B00h. It does not read a FAT or follow the file chain here. |
| `013E..014D` | CH=media byte, DL=BPB drive byte; BX=data-LBA low word and AX=data-LBA high word. Far jump to **0070:0000**. |
| `0160..0180` | Converts 32-bit LBA DX:AX to cylinder/head/sector using the BPB geometry, checking the quotient fits the intermediate division. |
| `0181..019D` | BIOS INT 13h AH=02h read using computed CHS and BPB drive byte. |

On this image the three initially loaded sectors are LBA 33..35, cluster 2..4,
which do belong to IBMBIO. A fragmented first three sectors or reordered root
entries would violate this loader's explicit assumptions. Later FAT traversal
in IBMBIO does not remove this initial contiguity requirement.

The loader checks the two names, not file sizes or complete integrity. BIOS
read/translation failure and name mismatch reach `00ED`: print the embedded
error text, wait with INT 16h, restore the saved diskette-vector address and
invoke INT 19h. The source BPB drive byte at 0024h is zero; this analysis proves
the floppy-A boot profile, not a correct handoff from every possible boot drive.

## IBMBIO's first stage is itself another loader

The first instruction of raw `IBMBIO.COM`, `E9 35 01`, targets **file 0138h**
when loaded at 0070:0000. There is no PSP and no 0100h COM bias in this path.

At `0138..01E3`, it saves the boot handoff and copies the diskette table to
0000:0522h, repointing INT 1Eh again. It reads geometry, allocation and volume
fields from the boot BPB into its own variables. At `01E9..0237`, it uses INT
12h conventional memory size to choose high temporary storage: one sector plus
one paragraph for a FAT-sector buffer, then 05A6h bytes rounded to paragraphs
for a relocated copy of this loader. It copies **05A6h bytes from file offset
zero**, then RETF-transfers to offset 0238h in that high copy. The exact high
segment depends on the BIOS-reported conventional memory size and is not a
constant established by the file alone.

At `0238..029B`, the high copy sets SS=CS/SP=0105h, computes cluster-byte size
and selects a FAT12 or FAT16 traversal path based on calculated cluster count.
At `02A1..0338`, it accounts for the already-read three sectors, reads any
needed remainder of the initial cluster, and moves the bytes after the loader
prefix down to 0070:0000. In this one-sector-per-cluster image, 1536 initially
loaded bytes minus the 05A6h-byte prefix leave **90 bytes** for this first move.

At `0339..039A`, it repeatedly gets the next FAT cluster and reads its sectors
into the low destination, advancing the output offset. The FAT12 helper
`0463..04E1` computes cluster + floor(cluster/2), handles an entry spanning two
FAT sectors, selects the odd/even 12-bit half and recognizes FF8h+ end markers.
The alternate FAT16 path at `04C4` reads 16-bit entries and recognizes FFF8h+.
`04E2..0531` caches the relevant FAT sector in the high temporary buffer.
`03B4..0462` reads CHS batches bounded by track remainder, with a counter
initialized to five and BIOS reset between failed attempts. Error exhaustion
reaches the loader's error/reboot path at `0532`.

The end path `039C..03B3` restores media, drive and data-LBA handoff registers
and far-jumps to **0070:0000 again**. This time the byte stream at that address
starts with original file offset **05A6h**, not the original file header.

For subsequent BIOS-image analysis:

```
resident image offset = raw IBMBIO file offset - 05A6h
initial resident physical address = 0700h + resident image offset
```

The first resident instruction is `E9 EE 15`, targeting resident offset
**15F1h**, raw file **1B97h**. A disassembler that keeps raw file offsets as IPs
will still resolve relative branches, but will misinterpret absolute data and
code references in this image.

## Resident BIOS and DOS initialization: bounded findings

Following the resident entry at raw file 1B97h reveals real initialization,
rather than an ordinary application entry:

- Resident `15F1..1647` saves handoff state and selected old interrupt vectors.
- Resident `1648..167C` installs handlers for INT 13h, INT 1Ah, INT 15h and
  INT 19h using offsets 0688h, 0648h, 0734h and 06F4h in the BIOS segment.
- Resident `16E1..16E7` switches to SS=0, SP=0700h. This differs from the
  temporary high loader's stack and the original sector-zero stack.
- Resident `18EE..1936` asks BIOS for drive geometry and drive type, including
  testing AH=02h from INT 13h AH=15h as a change-line-capable drive indication.
- Resident `1B29..1B57` makes far transfers through an indirect helper at
  `15E4`, passing BP=05A6h and BP=06D1h. The exact target content and the DOS
  loading/patching phases are **not yet fully decoded**.
- Resident `1B87..1BAF` loops through cluster-based loading helper `22BD`, then
  transfers to **0464:0269**. It is unsafe to equate this address with a raw
  IBMDOS file offset without following the preceding relocations and copies.

Raw `IBMDOS.COM` starts `E9 86 78`, targeting raw file **7889h**. Its entry
begins with CLI/CLD, saves incoming state, copies a 136Ah-byte block to a segment
obtained through a CS-relative pointer, installs SS from its data segment with
SP=0920h, and initializes several segment-bearing tables. The helper at raw
`7864..7888` tests FLAGS high bits to distinguish CPU classes; its result picks
one of two subsequent constants. These are static control-flow observations.

Two entry immediates are conspicuous: raw `7891` loads BABAh and raw `7934`
loads B5B5h. The entry also refers to CS:B5B6h, beyond the raw file's length.
These facts, together with the resident mapping below, mean the disk file is
not a self-contained COM load model. Whether each conspicuous immediate is a
patched sentinel, a valid deliberate value, or part of an initializer contract
requires following the actual bootstrap writes; this pass does not assume it.

The controlled runtime map in `build/pcdos-re/map.json` identifies INT 21h at
0006:3FFEh and finds an exact 32-byte match at raw `IBMDOS.COM` offset 029Eh.
That matched span has physical-minus-file bias **3DC0h**, and CS-relative
IP-minus-file bias **3D60h**. Applying the same bias to the raw entry gives
0006:B5E9h, and CS:B5B6h would correspond to raw 7856h. This is a **mapping
hypothesis outside the matched span**, not proof that all initializer bytes
retain that bias or remain resident. The kernel's loading and relocation must
be reconstructed before assigning all absolute addresses from the raw file.

## Reproduction and remaining questions

The bounded excerpts were produced with GNU objdump's `-b binary -mi8086
-Mintel` mode. `boot-sector.bin` contains exactly disk bytes 0..511.
`boot-bio-resident.bin` contains `IBMBIO.COM[0x5A6:]`; its file offsets therefore
are the initial resident offsets used above. Regenerating these excerpts does
not execute or alter the supplied artifacts.

This pass answers how sector zero reaches the BIOS loader, why only three
initial sectors are required, how the rest of IBMBIO follows the FAT, and why
the system COM files require distinct load models. It does not yet answer all
of DOS loading, initialization fixups, CONFIG.SYS processing, HMA relocation,
or the handoff to COMMAND.COM. The next boot trace should watch 0070:0000 on
both entries, the relocated high loader, and each write to the initial DOS
image, recording CS/DS/ES/SS and copy source/destination ranges at every stage.
