# Closed-file rename, move and deletion

AH=56h now renames a closed regular file on C:, including moves between existing
directories on the same drive. It resolves DS:DX and ES:DI independently, rejects
an existing destination without overwriting it, and reports cross-drive requests
as error 17. Same-directory changes replace only the 8.3 name; cross-directory
moves copy the directory record and retire the old record. Attributes, timestamp,
size and first cluster are preserved; file data and FAT links are not copied.

AH=41h marks a closed file's directory entry deleted, then releases its validated
FAT chain and writes both FAT copies. Read-only targets and active matching SFT
entries are rejected. Writable A:/B: copies are now supported; see [FLOPPYWRITE.md](FLOPPYWRITE.md). Directory removal and same-parent directory renaming now have separate probes in
[DIRGROW.md](DIRGROW.md) and [DIRRENAME.md](DIRRENAME.md). Wildcards, comprehensive
sharing semantics and transactional recovery remain unfinished. The interface follows Microsoft's
[MS-DOS system-call reference](https://pcjs.jdmulloy.com/documents/books/mspl13/msdos/encyclopedia/section5/).

These operations require closed files: DOS documentation warns against renaming
or deleting open files. The native implementation explicitly rejects them to
avoid stale SFT entry identities. Cross-directory moves publish the new entry
before removing the old; if removal fails, it attempts to retire the new entry.
A failed rollback or interruption can still require filesystem recovery. There
is no claim of power-loss atomicity.

## Reproduction and evidence

`make test reference-test` includes `tests/renames.py`. The standalone
`RENDEL.COM` probe runs unchanged on native FAT12/FAT16 C: and on a writable
temporary PC DOS A: copy. It creates two directories and a 5,005-byte payload,
renames it within its directory, rejects an existing target, tests read-only
delete rejection, moves it to the other directory, preserves time/date/data,
creates and deletes another allocated file, and checks that deletion returns
free space to the prior count. Native-only checks cover cross-drive rejection
and open-file rename/delete guards.

Independent host inspection checks both FATs, exact content, timestamps, absence
of deleted/old names, allocation count and the unchanged original first cluster.
A second boot verifies persisted names/data without changing the image. The
source boot/reference images are checked unchanged. `build/rename-results.json`
records executable/source hashes, metadata and consoles.

The shared probe initially expected access-denied (5) for AH=41h applied to a
directory. The supplied PC DOS returned file-not-found (2). The implementation
and probe now match that observed result for non-root directories. Other DOS
path/error edge cases are not established by that comparison.

## Windows Setup

After rename/delete support, the ten-second bounded observation reaches **27%**,
copying WFWSETUP.DLL, instead of stopping at the first temporary DLL. The run no
longer reports AH=56h or AH=41h as unsupported. Longer captures use:

```sh
python3 tools/winprobe.py --express-setup --writable-destination --settle-seconds 30
```

The thirty-second capture reaches the **insert Windows for Workgroups 3.11
Disk 2** prompt on B:. Host inspection finds 15 regular files totaling 2,093,261
bytes, with matching FAT copies. COMMDLG.DLL is now present under its final name
and has the same 97,936-byte hash as the earlier temporary file. Per-file hashes
are saved in `build/windows-copied-files.json`; the screenshot text and kernel/
media hashes are in `build/windows-destination.json`.

The writable destination remains a disposable 24 MiB FAT16 volume; vendor source
media remains read-only. The JSON/snapshot are investigation artifacts and may
contain copied vendor payloads, which retain their existing rights. This is not
a successful Windows installation or enhanced-mode acceptance result. AH=34h
(InDOS pointer), AX=6601h (code-page query), XMS/A20 and subsequent startup
requirements remain unverified or unfinished.

The newly added application collections were inventoried separately and have
not been executed. See [APPS.md](APPS.md).
