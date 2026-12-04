# Legacy FCB deletion

INT 21h/AH=13h now deletes exact and question-mark wildcard names through the
existing search, path and unlink services. Standard and extended FCBs select
the drive's current directory. The implementation uses a private search DTA
and restores the public DTA pointer. It does not allocate a handle or truncate
the caller's JFT. At least one successful unlink returns AL=0; no successful
unlink returns AL=FFh. Read-only entries, directories and volume labels are
skipped. The FCB pattern converter permits question marks only for this path;
FCB record open/create continues to reject them.

## Runtime evidence

`tests/fcbdeletes.py` installs the identical standalone `FCBDEL.COM` on disposable
PC DOS and GPLDOS media. Both pass exact deletion, two-file wildcard deletion,
missing-file failure, read-only protection, standard-FCB rejection of a hidden
file, extended-FCB hidden deletion, and a mixed wildcard whose read-only match
is retained while the writable match is deleted. The probe verifies unchanged
public DTA pointer and sentinel bytes. Host inspection independently checks
both FAT copies, reclamation of all deleted-file clusters, preserved unrelated
file data and metadata, and absence of deleted names.

The suite runs on 1.44 MB FAT12 A: and a 24 MiB FAT16 C:. For PC DOS only, the
test wraps the FAT16 volume in a temporary MBR partition at LBA 63 and sets
the BPB hidden-sector count. GPLDOS still uses its supported unpartitioned
volume; this test does not establish GPLDOS partition support. The failed
initial PC DOS run with an unpartitioned hard disk prompted this harness
correction, not a change to the FCB API.

Separate reboots verify that the deleted exact-name FCB cannot open and the
preserved read-only FCB can open/close. Verification requires byte-identical
media afterward. The disposable IDE backend stays writable during that check;
QEMU rejected the read-only IDE configuration for the reference run. Floppy
reboot media is protected. All supplied source images remain unchanged.

Environment: QEMU pc/TCG, 16 MiB, FILES=40/FCBS=40 on PC DOS. Program/source/
result hashes, layouts and console markers are recorded in
`build/fcbdelete-results.json`. These are direct QEMU observations. REA's
`open_binary` rejected `IBMDOS.COM` as an unsupported binary format; no
decompilation result or REA Evidence record underlies the API findings.

## Remaining work

Subdirectory FCB deletion, open-file/process interactions, read-only media,
media changes, critical errors, device names and failures after partial progress
still need oracle tests. Directory/label skipping is an implementation policy
not established by this probe. FCB search and rename remain absent. This change
does not close the legacy-FCB or filesystem foundation gates.
