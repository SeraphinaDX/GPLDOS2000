# Original FIND utility

`src/utils/find.c` implements file and redirected-standard-input subsets of the bundled
FIND utility in C89 for Open Watcom's 16-bit large model. `make setup-disks`
compiles it and includes `FIND.EXE` in the setup floppy and payload hash
manifest. `MKSETUP.BAT` also builds and packages it; DOS-hosted compiler
execution remains unverified. `make diagnostic-disks` also packages the original
FIND clone; its README search is exercised by `make diagnostic-test`.

Supported forms use a quoted search string and one or more filenames, with
separate `/I`, `/V`, `/N`, `/C` and `/S` switches before or after filenames. Adjacent
slash-separated switches and a switch appended to a filename are supported.
The program reads
files incrementally and grows a line buffer up to 32 KiB. Its current limits
and parsing must not be mistaken for full FIND compatibility. The catalog
marks it **partial**, not complete.

## Reference observations

`make utility-test` runs 80 identical command-tail/input pairs against the supplied
`DOS/FIND.EXE` on PC DOS, then the replacement on PC DOS and GPLDOS. A standalone
original COM runner invokes EXEC, redirects stdout and stderr into separate
per-case files, and records each child's termination status. Host inspection
compares both streams byte for byte with the reference and compares all exit statuses.
The input files and executable must remain unchanged.
Captures now live in a LOGS subdirectory to avoid consuming two root-directory
entries per case; host verification reads them through the directory's FAT chain.

Verified cases include case-sensitive and `/I` matching, inverted selection,
line numbering, counts, combined separate switches, multiple files, empty
input, a final line without CRLF, Ctrl-Z termination and a 2,054-byte line.
An empty search string matches no lines. With `/V`, PC DOS still bases the
exit status on occurrence of the original search string, independently of
which lines it prints: an absent string prints all lines but returns 1;
an all-matching file prints none but returns 0. The replacement follows these
observations, including the empty-string `/V` case.

The extended suite checks missing-file diagnostics, invalid switches, unquoted
or unterminated search strings, invalid combined-letter switches, repeated
switches, switches after filenames, and quoted-filename rejection. Missing-file
and normal output messages go to the same streams as PC DOS. Mixed-file order
tests show that the result starts at 1, a match sets it to 0, and an open failure
sets it to 2; a subsequent file with no matches leaves that result unchanged.
This differs from either accumulating all errors or returning only the last
file's match status. Parsing errors are detected before any files are searched.

Thirteen cases exercise standard input with no filename. Before EXEC the runner
opens a fixture read-only and forces a duplicate onto handle 0, then closes its
extra handle. Each case reopens the input so offsets cannot leak between runs.
The child reads through its inherited handle. The replacement uses stdin when
the filename list is empty, omits the filename banner and prints a bare count
for `/C`. Reference comparisons cover the four search switches, empty terms,
empty input, Ctrl-Z, long lines and line numbering on a different input file.
Named-file cases also inherit redirected input but continue to use their named
files. The result report records the input filename for every command tail.

Wildcard probes establish `*` and `?` expansion through DOS Find First/Next,
including preservation of explicit drive prefixes. `/S` visits matching files
in the starting directory before descending through subdirectories in directory
order. It retains the filename pattern at each level, reports relative paths,
and supports `/N` and `/C`. Tests include two sibling directories, a nested
directory, a pattern that matches only below the starting directory, and a
recursive no-match case. Hidden/system files are included in file searches;
hidden directories are excluded from the tested traversal. Read-only files
remain searchable. Host checks verify unchanged directory/file metadata and
input contents plus identical FAT mirrors after the probes.

`/?` prints the reference-compatible usage text to stdout and returns 1. Help
works before or after the search arguments; an earlier invalid switch still
fails. A command with no arguments reports the required-parameter diagnostic.
Help lists pipe input as part of the command contract; a working
shell pipe implementation is still a separate kernel/shell requirement.

Byte-level probes now cover embedded NULs, bare CR, bare LF and a partial line
before Ctrl-Z, through both filenames and redirected stdin. PC DOS searches
past NUL bytes and preserves them in selected output; a NUL between letters
does not disappear to create a false match. LF-only selected lines retain LF
endings, while an unterminated final record receives CRLF. A trailing bare CR
is retained before that appended CRLF. The implementation uses explicit line
lengths and raw DOS handle writes for selected line bytes. Stdin is switched
to binary mode so the C runtime does not discard bare CRs. Header, count and
diagnostic formatting remains separate from raw line output.

The output report now uses a lossless Latin-1 byte mapping rather than ASCII
replacement decoding, so byte differences cannot be hidden by decoding.
The expanded native utility batch exceeded the old 10-second command-response
budget while still running. This test now uses an explicit 30-second budget;
other tests retain the existing default. QEMU is always terminated by the
harness after success or failure.

`build/find-results.json` records command tails, outputs, statuses, program and
probe hashes and source-image hashes. QEMU uses pc/TCG, 16 MiB and disposable
writable FAT12 boot copies. Supplied media and binaries are checked unchanged.
These are emulator observations, not decompilation findings.

## Open compatibility work

Interactive keyboard input, shell redirection/pipe syntax, complete switch/quoting rules,
localized messages, locked/device files and remaining file-error cases,
larger/boundary-length lines, DBCS/code pages, Ctrl-C and
output-write failures need further reference probes and implementation.
Syntax/error compatibility is established only for the cases above. The file
redirection probes establish a handle-inheritance contract, not console editing
or a shell pipe implementation.
Recursive traversal is bounded to 16 stack frames and 127-byte temporary paths;
the kernel's supported DOS path length is narrower. Deep/malformed trees,
directory-search errors and all recursion boundaries need further tests.
