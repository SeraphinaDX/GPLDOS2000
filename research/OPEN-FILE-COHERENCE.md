# Independent-open resize and dirty-close publication

`probes/openfilecoherence.py` opens COHER.DAT twice, leaves handle1 clean or
modifies its timestamp/data, resizes through handle2, then closes in either
order. Twelve profiles compare truncate0/extend8192 against initial4096 bytes.
Both runtimes match carry results, final size, readability and first16 bytes.
A stale dirty handle closing last after truncation can republish size4096 over
freed allocation, making the host reader reject the resulting file; this occurs
in reference and native and must not be classified as a native-only regression.

Full hashes of resize-only extensions can differ in the newly exposed range
which the probe did not write. A second six-profile matrix explicitly writes
4096 X bytes at offset4096, then repeats both close orders and dirty states.
All final file hashes match byte-for-byte. Successful setter/close AX differences
remain recorded; these are not asserted identical. Evidence:
`build/openfile-coherence-validation.json`, with raw initial/initialized reports.
The probe and results establish these cases, not global sharing or every cached
metadata interaction. No new kernel code was required beyond directorycache.

Latest buffered source is undergoing selected integration in the workspace;
`probes/integratecandidate.py` preserves inputs/results and explicitly excludes
the unresolved protected-floppy fixture. This cannot establish full-suite pass
or promote the candidate by itself. Main source/setup remain unchanged.
