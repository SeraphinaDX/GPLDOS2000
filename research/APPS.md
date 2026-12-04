# Added application inputs: future compatibility targets

The newly supplied inputs under `images/apps/` have been inventoried without
running installers, programs, demo scripts or download helpers. The collection
names below come from their folder names; product versions and runtime
requirements have not been verified by execution on GPLDOS.

| Collection | Files | Bytes | Observed packaging |
| --- | ---: | ---: | --- |
| CheckIt 3.0 (1991) | 2 | 737,280 | Two 360 KiB floppy images |
| DOOM II | 18 | 15,552,617 | Loose executables, WAD and configuration/documentation |
| Descent | 17 | 6,539,860 | Loose executables, game data, drivers and configuration |
| Lotus 1-2-3 4.0 for DOS | 8 | 8,848,453 | Six 1.44 MB floppy images and text files |
| Microsoft Flight Simulator v5.0 | 588 | 6,986,313 | Executable, overlays, data and nested files |
| demotest-master | 13,708 | 111,992,064 | Demo collection, prior test markers, utilities and scripts |

`research/app-inventory.json` records per-collection path/count/size metadata,
common extensions, and SHA-256/initial-byte records for top-level app files.
Bulk demo-tree files are counted but not individually hashed. Selected top-level
demo support files are hashed, including CWSDPMI, DOS4GW, DOS32A and CTMOUSE;
their presence does not establish which demos use them. Existing PASS/FAIL
markers belong to the supplied collection and are not GPLDOS test results.

Reproduce from the repository root:

```sh
python3 tools/appinv.py > research/app-inventory.json
```

The original binaries/data remain separate from implementation and test sources.
They retain their existing rights; this project's original-source GPL grant does
not relicense them. No new app has been attempted on GPLDOS yet.

## Later investigation checklist

- Record source identity and installer/runtime requirements before each run.
- Use disposable copies and the original kernel image; capture commands, DOS
  calls, screen state, hashes and exit behavior.
- The current floppy backend does not support 360 KiB geometry, so CheckIt media
  needs geometry support or a documented extraction/import step first.
- Lotus media uses the already-tested 1.44 MB size, but that alone does not prove
  installer, file, memory or display compatibility.
- Loose-file apps and the large demo tree need a controlled import path, enough
  filesystem capacity, and individual execution bounds. Inspect each program's
  actual loader/memory/driver needs rather than inferring them from names.
- Re-establish any demo PASS/FAIL result using a new recorded GPLDOS run.

Windows enhanced-mode compatibility remains the active implementation target;
this list preserves the new inputs for subsequent application testing.
