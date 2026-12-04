# Default critical-error interaction

The original default INT24 handler in `src/critical.inc` uses BIOS output and
keyboard input, avoiding redirected-handle recursion. It displays the numeric
error, operation and device name (or drive), then offers Abort and the choices
allowed by the incoming AH flags. The wording is original; it does not copy the
vendor's diagnostic text. Invalid or disallowed keys ring the bell. The handler
flushes BIOS typeahead after displaying the prompt and clears the pending console
scan byte. The selected action returns through the existing critical-error path.

`tests/driverdefaultoracle.py` compares seven live-input scenarios with PC DOS:
FF, II, RFF, invalid-X followed by FF, Ignore-only with a rejected F, Fail-only
with rejected R/I, and Retry-only with a driver that recovers. It compares API
results, request counts, empty keyboard queues and redirected-output isolation.
The QMP observer captures text VRAM and BIOS keyboard queue pointers before
injecting each choice. Both systems discard prequeued choices. The fixture's
private debug-port failure marker synchronizes repeated prompts and rejected keys.
`build/driverdefault-oracle.json` records both systems' captures and image hashes.

`tests/driverdefaultabort.py` exercises Abort with all choices allowed and with
Abort alone. A parent observes termination status 0200, one-shot status retrieval,
restored vectors, a later successful EXEC, idle critical/InDOS flags and unchanged
active-SFT count. Results are in `build/driverdefaultabort-results.json`.

`tests/driverdefaultcolumn.py` seeds cooked column one before the errors, then
prints TAB and Y after the prompts. PC DOS resets its cooked column even when
stdout is redirected: the file receives eight spaces, while actual console
output ends at column nine. The native handler now resets `console_column` after
its answer's CR/LF. Both redirected and console cases compare equal; results are
in `build/driverdefaultcolumn-results.json`.

These tests cover installed character-driver failures. They do not complete
block-device critical-error routing, broader DOS error policy, internationalized
messages or all default-handler entry contexts. QEMU uses stdio monitoring and
disposable copies; the supplied reference media remain unchanged.
