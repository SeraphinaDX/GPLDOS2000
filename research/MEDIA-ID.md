# DOS media-identifier query

DIR's saved header routine calls AX=6900h at transient CS:1F5Ch. Existing saved
kernel decompilation was inspected before implementation. The supplied kernel
INT21 table maps AH=69h to CS0006:4E8Eh; the broad kernel export includes its
pseudocode and assembly. The wrapper selects generic IOCTL 0866h for AL=0,
0846h for AL=1, and rejects larger subfunctions. The complete kernel investigation
still has unresolved indirect, segment, FLAGS, data/code and initialization
regions; the successful export is not full semantic recovery.

Original `src/mediaid.inc` implements the getter through the existing dedicated
boot-sector scratch reader. Both AX=6900h and AX=440Dh/CX=0866h use it. It returns
the BPB serial, eleven label bytes and eight filesystem identifier bytes. The
native getter preserves the packet's input information-level word. Native return
AX also depends on the buffer offset; the observed floppy-driver result follows
the existing generic IOCTL return helper rather than an assumed zero result.

`make media-id-test` checks fourteen native/clone cases: default/explicit drive,
high BX bits, several buffer low offsets, a nonzero information-level input,
both getter entrypoints, rejected subfunction and invalid drive, each with clear
and set incoming carry. It compares complete AX/CF and packet bytes, checks four
post-packet canaries and verifies that the boot sector was not modified. The test
volume deliberately has a different directory label and BPB label, plus a custom
filesystem text: the getter returns the BPB bytes, not the directory entry or an
invented FAT identifier. Reports and the original test assembly are retained in
`build/mediaid-reference.json`, `build/mediaid-clone.json` and
`build/mediaid-validation.json`.

Repeated diagnostic prefix/word/suffix output was factored in `src/kernel.s` to
make room without increasing the 56 KiB image/stack limit. Trace counters and
message content remain, and the ordinary startup/query/error paths are exercised
by the boot and getter checks. This change does not implement the setters
6901h/0846h. Legacy BPBs, partitioned/FAT16 media, critical I/O recovery and buffer
wrap behavior remain open query coverage requirements. The separate full-suite
run remains pinned to the preceding IF-stage kernel, not this getter kernel.
