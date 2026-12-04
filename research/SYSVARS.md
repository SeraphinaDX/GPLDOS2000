# DOS list of lists: initial implementation

AH=52h returns a stable ES:BX pointer into the kernel. The word at BX-2 points
to the real first MCB (segment 1FFFh), shared with allocation/free/resize services.
The DOS 3.3-shaped structure also exposes sector size, two A:/B: root-only CDS
records, drive counts, and a NUL device header with callable strategy/interrupt
entry points. DPB pointers now refer to the linked A:/B: records described in
[DISKINFO.md](DISKINFO.md). The SFT and CON pointers now refer to live structures; see [SFT.md](SFT.md).
CLOCK$, buffer-chain and FCB pointers remain unavailable.

The layout follows [RBIL's AH=52h tables](https://fd.lod.bz/rbil/interrup/dos_kernel/2152.html).
The two-drive count reflects GPLDOS's restricted namespace; the conventional
DOS default of at least five LASTDRIVE records is not implemented. The CDS
records describe paths and flags and now link to the DPBs; complete DOS internal
disk/driver behavior remains unfinished. NUL, CON, AUX and PRN are published device headers;
console handle services still use BIOS directly. Arbitrary device loading and
DOS internal-state compatibility remain unfinished.

The original NUL request routines use the two-entry request interface described
in Microsoft's [device-driver documentation](https://github.com/microsoft/MS-DOS/blob/main/v2.0/source/DEVDRIV.txt).
Read/write requests finish without transferring data or changing the byte count,
matching the PC DOS observation below. NUL handle reads independently return EOF.
Selected status/flush requests complete; other commands return unknown-command
status. Only read/write requests currently have shared reference coverage.

## Reproducible observations

`SYSVARS.COM` is one standalone binary run on GPLDOS and PC DOS by
`make test reference-test`. It checks stable query pointers, bounded MCB traversal,
its PSP's ownership, newly allocated memory appearing in the arena, freed memory
being free or coalesced away, sector size, A:'s root CDS path/physical-drive flag,
and the NUL header name/character bit. It calls NUL's actual far strategy and
interrupt entry points with read and write packets, checking completion and
preserved counts. PC DOS returned status 0100h and count 7 for a raw read of 7;
the initial assumption that the raw driver itself cleared the count was rejected.
No supplied media is modified.

## Windows Setup evidence

The SETUP.EXE extracted from the supplied Windows disk 1 is 244,255 bytes, SHA-256
`fc5f92f38fe23fd737f9a3f3e5ee432ae35128bc7ebc0897c972afb3279556f7`.
Local GNU objdump in i8086/Intel mode identifies these file offsets:

- `0x4B40`: AH=52h, then read ES:[BX-2] at `0x4B44`; the following code walks
  MCB headers, checks ownership and calls AH=49h on selected blocks.
- `0x6792`: AH=52h, then read ES:[BX-2] at `0x6796`; the subsequent loop checks
  M/Z headers, owners and sizes.
- `0xAE4E`: AH=52h; subsequent reads access list+21h and list+16h/18h and walk
  directory flags using a version-selected CDS stride (81 bytes for DOS 3.x).

These are static instruction observations, not proof that all three sites ran.
Reproduce by reading SETUP.EXE with `tests/reference.py`'s `Fat12.read`, writing
an extracted temporary copy, and running:

```sh
objdump -D -b binary -m i8086 -Mintel --start-address=0x4b40 --stop-address=0x4b7d /tmp/gpldos-setup.exe
```

`make windows-probe` now captures Setup's welcome screen with ENTER/F3/F1
choices. No AH=52h unsupported marker appears. Subsequent query, search and DPB
work is recorded in [SEARCH.md](SEARCH.md) and [DISKINFO.md](DISKINFO.md). It does
not establish XMS installation or Windows enhanced mode.
The probe uses QEMU pc/TCG, 16 MB, read-only A:/B:, and no hard disk; its JSON
includes media/kernel hashes, VGA text and registers. REA was unavailable in this
session (no connected tools or cached CLI), so these are ordinary local binary
inspection and QEMU observations, not REA Evidence records.

Subsequent per-drive current-directory updates and the optional C: records are
covered by [WRITE.md](WRITE.md); the original root-only description above records
the initial AH=52h stage.
