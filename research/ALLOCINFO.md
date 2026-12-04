# Legacy allocation queries

The original kernel now routes INT 21h AH=1Bh and AH=1Ch to shared disk
selection and geometry handling in `src/disk.inc`. AH=1Bh selects the current
drive. AH=1Ch accepts DL=0 for the current drive and one-based explicit drives.
Successful calls return AL=sectors per cluster, CX=512, DX=total data clusters
and DS:BX pointing at the selected cached FAT's media descriptor byte. AH is
preserved. Invalid drives return AL=FFh without replacing CX or DX.
Both calls preserve the incoming carry flag on success and invalid-drive
results in the tested cases; the probe checks both set and clear carry.

`python3 tests/allocinfo.py` assembles an original COM probe, runs it on
PC DOS and GPLDOS disposable images, and captures the returned geometry and
media byte through the returned pointer. Cases include current-drive queries,
explicit A: and C:, and invalid drive 26. The FAT12 fixture has 2847 clusters,
one sector per cluster and media F0h. The 24 MiB FAT16 fixture has 12255 clusters,
four sectors per cluster and media F8h. PC DOS uses an MBR partition at LBA 63;
GPLDOS uses its currently supported unpartitioned disk. The FAT16 disk and
original boot images are checked unchanged. Probe/source hashes and returned
values are recorded in `build/allocinfo-results.json`.

This is initial coverage. Absent or changed removable media, DS:BX pointer
lifetime after selecting another disk, callers accessing more than the media
byte, switching the current drive and broader geometry support remain open.
No claim is made that the returned pointer exposes PC DOS's private buffer
layout beyond the observed media byte.
