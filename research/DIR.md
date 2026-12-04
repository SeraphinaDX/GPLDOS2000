# COMMAND DIR reconstruction

DIR is not implemented yet. Its complete compatibility scope remains open.
Saved whole-program COMMAND exports include the 11B3h dispatcher and its helper
call graph. The recovered pseudocode merges shared tails and retains uncertain
FLAGS/register/segment inputs; it is research material, not implementation
source. The 1EF9h header helper searches the root volume label and calls AX=6900h
for the serial. That required the original media-ID getter described in
[MEDIA-ID.md](MEDIA-ID.md).

`make command-dir-reference` records forty-one native cases covering normal,
bare, wide and lowercase listings; attribute and sort keys/negation; recursive
listings; wildcard/explicit/missing paths; current and drive-relative paths;
invalid options; multiple arguments; and DIRCMD environment defaults/overrides.
The disposable nested FAT12 fixture contains deterministic timestamps, sizes,
readonly/hidden/system entries, dot entries and empty/nonempty subdirectories.
It pins serial/label and pads each test image to 150 free clusters. This permits
later exact free-space comparisons across runtimes without hiding mismatches.
Free-space queries must occur after listing/totals output: the redirected output
file itself has already allocated clusters by then.

Observed normal rows are 41 bytes before CRLF, with a 13-character name field,
an 11-character size field, and the date/time suffix. Directories contribute to
the file count, including dot entries in normal listings. Bare listings omit
headers, totals and dot entries. Wide redirected output contains literal tabs.
Sort keys are stable in the observed equal-key cases; default /O groups
and sorts by name. Recursive output has different header spacing and a final
aggregate. Traversal ordering beyond the two-directory fixture, pagination,
help/localization, large directories and error recovery still require work.

The first grouped probe stopped after a child changed the shared DOS current
directory: subsequent launchers were then searched from that directory. The
harness now records the child's exit status and restores its own root working
directory before saving results and advancing to the next case. The original
failure log is retained. This is fixture cleanup, not a change to COMMAND's
current-directory behavior. Native output files, complete EXEC status words,
VGA screens, commands and fixture producers are saved in
`build/command-dir-reference.json` and `research/probes/commanddirreference.py`.
The current image still has no DIR entrypoint; passing research observations do
not establish a DIR implementation.
