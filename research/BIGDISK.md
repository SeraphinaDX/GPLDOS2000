# 24 MiB FAT16 destination

The writable-destination harness now creates a **24 MiB C:** volume instead of
the original 1.44 MB test volume. It has 49,152 sectors, 512 bytes per sector,
four sectors per cluster, two 48-sector FATs, and 512 root entries. The root
starts at sector 97, data at sector 129, and there are 12,255 data clusters:
**25,098,240 allocatable bytes** before directories/files. The maximum valid
cluster number is 12,256. This exceeds Setup's observed 14,000,000-byte minimum.
The disk remains an explicitly mapped unpartitioned destination on BIOS 80h.

This is a FAT16 implementation, rather than an enlarged file around the old
FAT12 layout. The kernel selects FAT entry width, cluster stride, directory
locations, volume bounds, DPB fields and free-space results from the supported
BPB profile. Microsoft defines FAT type from the data-cluster count; the volume
is within the FAT16 range. See the [Microsoft FAT specification](https://www.pcjs.org/documents/papers/microsoft/MS_FAT_OVERVIEW_103-2000-12-06.pdf).
FAT12 floppy handling and the earlier small test C: profile remain supported.

The larger FAT cache occupies physical 9000h through EFFFh (segment 0900h,
24 KiB), below the kernel at 10000h and outside the allocatable arena starting
at 20000h. It does not overlap the reserved root PSP/environment. Directory
initialization clears every sector of a new cluster. File reads handle sectors
within a cluster before following the FAT link; directory lookup/search and
FAT flushing use the same selected geometry. FAT16 end-of-chain entries and
16-bit allocation updates are separate from FAT12 packed entries.

## Verification

`make test reference-test` includes `tests/bigvol.py` and `BIGREAD.COM`.
An independent host parser derives layout from the BPB and seeds an original
70,037-byte fragmented file starting above cluster 0FFFh. The native probe checks
DPB/free-space geometry and reads the whole file in 2,049-byte chunks while
interleaving A: queries, repeatedly switching FAT12/FAT16 caches.

The directory probe creates nested directories, verifies a two-cluster free-space
change, searches within the parent, and is rerun after reboot. Host inspection
checks both FAT copies, metadata/parent links, all cleared sectors, allocation
counts and byte-identical read-only verification. A further case allocates new
directories at clusters 4095/4096, crossing the FAT12 range and a FAT-sector
boundary. An unsupported large-volume geometry is rejected without modification.
`build/bigvol-results.json` records geometry, image hash and captured probe output.
The original small-volume and PC DOS comparison suites still pass.

## Windows Setup

Run:

```sh
python3 tools/winprobe.py --express-setup --writable-destination
```

The harness still keeps the supplied Windows source read-only, and creates a
fresh destination for every run. It saves `build/windows-destination.json` and
`build/windows-destination.img`. After the bigger disk is attached, Setup passes
the space check and reaches file copying. Independent inspection of the saved
image finds WINDOWS at cluster 2 and WINDOWS/SYSTEM at cluster 3, with both FAT
copies matching and no ordinary files allocated.

Setup's dialog names COMMDLG.DLL and claims an existing read-only file. The saved
volume has no such file, so this is not evidence of an actual read-only target.
The improved trace explicitly records unsupported AX=3C00h (create file).
Earlier unsupported services include AH=0Dh (disk reset), AH=34h (InDOS pointer),
and AX=6601h (code-page query). This preceded the file-write work now covered
by [FILEWRITE.md](FILEWRITE.md); earlier failures may also affect the error path. Unsupported calls and ordinary errors
now have separate diagnostic budgets so repeated failed searches do not suppress
later unsupported-call evidence. This remains a bounded failed setup attempt,
not successful installation or Windows enhanced-mode operation.

Partition discovery, general BPB layouts, directory-chain growth and crash
recovery remain unfinished. Initial file creation/writes now have separate probes. The host volume tool defaults to
24 MiB and refuses to overwrite an existing path:

```sh
python3 tools/mkvol.py build/new-c.img
```
