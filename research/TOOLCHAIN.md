# Open Watcom toolchain investigation

The supplied `compiler/open-watcom-2_0-c-linux-x64` is a Linux x86-64 ELF
self-extracting ZIP containing Open Watcom C/C++ 2.0. Its SHA-256 is
`03e86a7fc631c2e463afd062f65f1ded3c8dd0ea2d49d8827fce186e5e2e3f5d`.
The embedded `readme.txt` documents the WATCOM, INCLUDE and PATH environment
variables. The archive includes Linux tools in `binl64/` and DOS tools in
`binw/`, including C compilers, assembler and linker.

## Initial compile check

Extracted `binl64/`, `h/`, `lib286/` and `lib386/` to
`/tmp/gpldos-watcom` without executing the installer or changing system paths.
With WATCOM set to that directory, INCLUDE to its `h/`, and `binl64/` on PATH,
the Linux-hosted compiler successfully compiled and linked all three original
C tools as DOS/4G executables:

```sh
wcl386 -q -bt=dos -l=dos4g -fe=/tmp/gpldos-watcom/mkimage32.exe -fo=/tmp/gpldos-watcom/mkimage32.obj tools/mkimage.c
wcl386 -q -bt=dos -l=dos4g -fe=/tmp/gpldos-watcom/fixture32.exe -fo=/tmp/gpldos-watcom/fixture32.obj tools/fixture.c
wcl386 -q -bt=dos -l=dos4g -fe=/tmp/gpldos-watcom/mkexe32.exe -fo=/tmp/gpldos-watcom/mkexe32.obj tools/mkexe.c
```

The DOS/4G image builder has only been compiled/linked. DOS/4G runtime
availability and execution remain to be checked.
A 16-bit large-model `wcl -bt=dos -ml` attempt on `mkimage.c` fails: the
1,474,560-byte static image exceeds the application size limit and the full-image
`fwrite` count exceeds 16-bit `size_t`. Use the 32-bit build for this tool;
C89 syntax alone does not imply suitability for a 16-bit memory model.

The kernel and test probes still require GNU assembler syntax and GNU linker
scripts. Watcom's assembler/linker are not established replacements. `BUILD.BAT`
currently invokes DJGPP tools; its program list now includes the newer probes
and builds ENVCHILD before ENVPATH. A successful Open Watcom cross-compile does not close the
DOS-hosted build acceptance gate.

## DOS execution and output equivalence

`make watcom-test` extracts the supplied package to a temporary directory and
compiles `fixture.c` and `mkexe.c` with `wcl -q -bt=dos -ml -k8192`.
The standalone `WATTOOLS.COM` runner executes these C programs on both PC DOS
and GPLDOS, checks successful child exit statuses, and captures their diagnostics.
Independent host inspection requires the 70,037-byte fixture, empty fixture,
segmented MZ executable and alias executable to match the native GNU-generated
outputs byte for byte. Both runtimes pass in QEMU pc/TCG with 16 MiB RAM.
`build/watcom-results.json` records compiler-package, program and disk hashes
and console output. Source disks are checked unchanged.

The first run exhausted space on the temporary PC DOS distribution disk while
writing the MZ output. The harness now empties unused SETUP overlays plus AV1
and PCM1 only in that disposable copy. No tool-source change was necessary.
This test also cross-compiles the 32-bit image builder, but does not execute it.
It establishes execution of two Watcom-built C programs on the new kernel,
not execution of the compiler on DOS or completion of the whole build.
