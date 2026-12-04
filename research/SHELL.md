# Command lookup foundation

The same original lookup/redirection foundation now supports a separate
[COMMAND.COM](COMMAND.md), tested as a secondary shell on PC DOS and GPLDOS.

The development shell now tries `.COM` then `.EXE` for external command tokens
without a filename extension. Explicit extensions are used unchanged. Only
file/path-not-found EXEC errors trigger the second candidate; a malformed COM
does not cause an unrelated EXE to run. The latter policy is tested locally,
not established here as a PC DOS oracle result.

The parser accepts external tokens up to 63 bytes (59 before an implicit
four-byte extension), ignores leading spaces/tabs and recognizes spaces/tabs
as the argument separator. A directory component's dot does not count as the
filename extension. The existing DOS path resolver and EXEC loader perform
path validation and loading. The argument tail retains its leading separator
and is passed unchanged through the PSP. These are original implementation
changes; the public INT 21h EXEC interface does not itself append extensions.

`tests/shelllookup.py` runs standalone COM and valid MZ fixtures through both
the supplied PC DOS command interpreter and GPLDOS. It checks COM-before-EXE
precedence, EXE-only implicit lookup, explicit extensions, explicit A: paths,
paths longer than the former 15-byte limit, a dotted directory name, leading
spaces and the exact PSP tail of an implicitly selected MZ executable.
The native test also covers missing explicit/implicit files and a malformed
COM with a valid EXE beside it. All test disks are disposable and protected;
source and execution-media bytes are checked unchanged.
Results and source hashes are in `build/shelllookup-results.json`.

## External-command file redirection

`src/shellio.inc` adds `<`, `>` and `>>` for external programs. It removes
redirection clauses outside quoted arguments, resolves COM/EXE candidates
before opening output files, saves affected standard handles with DOS duplicate,
and installs file handles with forced duplicate. Output creation truncates;
append opens and seeks to EOF, or creates a missing file. Saved standard handles
are restored and closed after success, failed attachment or failed EXEC.

`make shell-test` runs lookup tests and `tests/shellredirect.py`. The latter
executes the same Watcom-built FIND through PC DOS COMMAND and the GPLDOS shell.
Host inspection compares output bytes for input/output combinations, append,
new append files, truncation, a quoted literal `<`, repeated redirection,
unknown programs, missing input and read-only output. An independent COM probe
uses IOCTL to require that handles 0 and 1 are character devices afterward.
The native-only negative tests also verify restoration after a malformed MZ
load and unchanged media after malformed/duplicate redirection syntax.

The PC DOS observation that an unknown program does not create its output
file led to resolving candidates before handle changes. The implementation
validates the entire syntax first and then attaches input before output;
other ordering combinations and side effects need separate reference probes.
The expanded probe now checks output-first commands too: when input is missing,
PC DOS retains an existing output and does not create a new one even when `>`
precedes `<`. A successful output-first command also matches. Quoted redirection
filenames produce no redirected result in both tested shells.
Only unquoted redirection filenames and one clause per input/output stream
are supported. Quoted search arguments remain intact for the child. Backup
handles are temporary JFT entries and are not currently hidden from child
inheritance. Failure messages still use the development shell's generic error.

Both tests use disposable writable FAT12 copies and verify unchanged supplied
images and input bytes. `build/shellredirect-results.json` records commands,
file contents, source hashes and console output. This establishes the tested
external-program subset, not general command-processor compatibility.
The keyboard harness now maps uppercase letters to shifted keys. An independent
MZ fixture checks the exact ` Alpha Beta` PSP tail on both runtimes, guarding
against omitted uppercase keystrokes in interactive comparisons.

This is a shell foundation, not a complete command interpreter. PATH
search, BAT execution, environment commands, pipes and essential
file/directory builtins remain open. Leading whitespace for internal commands
and full quoting/escaping rules are not covered by these external-command tests.
Redirection of builtins, stderr, device/pipe input, Ctrl-C and rollback after
partially attached redirections also need work.
