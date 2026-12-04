# DPBs, allocation policies and absent optional services

## Implemented subset

AH=32h and AH=1Fh return DOS 3.x-shaped DPBs for the fixed A:/B: FAT12
filesystem. Queries validate the actual boot BPB and return AL=FFh for invalid,
absent or unsupported media; successful queries return DS:BX. The list of lists,
CDS records and DPB chain now point to the same records. An optional test C: has
since been added; see [WRITE.md](WRITE.md). Geometry matches the
existing reader. AH=36h now computes free-cluster counts and directory metadata writes use an
EDD path on test C:. Unknown cached counts use FFFFh. The layout/interface follows
[RBIL's AH=32h documentation](https://fd.lod.bz/rbil/interrup/dos_kernel/2132.html).

The published block-device header supports two BIOS units. Its original far
strategy/interrupt routines implement reads through the kernel sector buffer,
report actual completed sector counts, reject writes as write-protected, and
reject invalid units, out-of-range sectors and unsupported commands. Raw reads
invalidate the FAT/sector selection caches so later handle operations reload
correct state. This is a limited read-only driver, not a complete DOS block
request interface: initialization, media-check, build-BPB and IOCTL requests
remain unsupported. Direct driver callers must supply valid request packets and
buffers; arbitrary caller-memory validation is not implemented.

AH=58h/AL=0/1 gets/sets conventional first-fit, best-fit and last-fit policies.
Allocation uses the selected policy; last-fit allocations split the highest
fitting free block at its high end. Invalid strategies fail without changing
the current policy. These policies follow Microsoft's
[MS-DOS system-call reference](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/).
There is no UMB arena: AX=5802h returns unlinked, and AX=5803h requests fail
with error1 without a provider, including unlink requests. Direct native
evidence corrected the earlier clone's accepted-unlink response. Policy
bits40/80 are now accepted with the measured conventional fallback; an actual
upper arena remains unimplemented. See UPPER-STRATEGIES.md for evidence and scope.

AX=5F02h explicitly reports error 1 because no network redirector is installed,
matching the supplied PC DOS reference. This is an unavailable-service response,
not network support. See [RBIL's redirection query](https://fd.lod.bz/rbil/interrup/dos_kernel/215f02.html).

## Reproducible checks

`MEMSTRAT.COM` passes unchanged on GPLDOS and PC DOS. It creates three separated
free holes while holding the remaining large free region. The same request goes
to the low hole under first fit, the smallest hole under best fit, and the high
end of the highest hole under last fit. It also checks an exact last-fit match,
invalid-strategy rollback, the no-UMB query, and restores the original policy.
The shared test tolerates error 1 when an unlink request is rejected by a DOS
without a UMB provider; it does not certify UMB support.

`DSKQUERY.COM` passes unchanged on both systems. It checks standard floppy
geometry, default and explicit DPB identity, invalid-drive status, a block-device
header and two-sector raw reads covering the boot sector and start of the FAT.
It adapts the driver-pointer offset to the DOS version returned by each system
(DOS 3.x and DOS 4+ layouts differ). It also verifies no installed redirector
and unchanged output buffers after that failed query.

Native-only invocations additionally check write protection, invalid and partial
end-of-media reads with completed counts, and invalid units. `tests/diskinfo.py`
mounts a distinct B: boot sector and checks B's DPB/unit selection, an invalid
cluster geometry, absent B:, and ordinary file I/O recovery afterward. All media
are read-only or disposable copies; source files remain unchanged.

Run `make test reference-test`; console results and shared executable hashes are
recorded in `build/boot-results.json` and `build/reference-results.json`.

## Windows Setup

The welcome capture no longer reports unsupported AH=32h, AH=58h or AH=5Fh.
Errors for linking unavailable UMBs, no installed redirector and missing files
remain; disappearance of an unsupported marker is not a compatibility pass.

`python3 tools/winprobe.py --express-setup` observes the welcome and
Express/Custom screens before sending ENTER at each. On two read-only floppies
with no C: destination, the captured dialog says Setup cannot create the
specified directory. The trace records failed C: directory changes, unsupported
AH=39h (create directory) and AH=59h (extended error). The bounded capture is saved
as `build/windows-express.json`; hashes, registers and VGA text accompany it.
This is an error path, not successful installation. Subsequent directory/extended-error work and the small writable C: are covered
in [WRITE.md](WRITE.md). Larger volumes, file writes, XMS/A20 and Windows enhanced
mode remain work.
