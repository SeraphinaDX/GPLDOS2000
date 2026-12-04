# CHCP and code-page service investigation

An original CHCP frontend and the observed kernel AH66 query/NLS delegation paths
are now present. Complete code-page/locale compatibility remains unfinished.

## Existing whole recovery inspected first

The supplied COMMAND table maps CHCP to transient2317, source file offset18823,
flags2. The saved whole export
build/pcdos-command-copy-registers-v1/analysis/functions/2000_2317.c was inspected
before implementation. It uses common parsers2480/2469, queries AX6601 for the
no-argument form, checks INT2F1400 before a set request, then calls AX6602 and
routes failures through extended-error/message helpers. Register/flag and far
memory uncertainties remain. The numeric range data at transient98EB,
file offsetBF5B, contains little-endian DWORD100 and999. Native boundary probes
below independently confirm those bounds.

Kernel dispatch AH66 maps to0006:4AA3. Its saved whole export was inspected:
AL1 reads the active/system code-page state, while AL2 queries INT2F1400 and
delegates to1401 when installed. Other paths return invalid function. The
generated C contains unresolved returned-register and flag assumptions and does
not establish the complete installed NLS protocol or country/table mutations.
Successful whole exports are not full semantic recovery.

Supplied COMMAND SHA256:
6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239.
Supplied kernel SHA256:
8e1283bb4421ff003a5b6097f6c3b7aa577258e7913a525b8be70acf2930bff6.

## Native baseline

research/probes/chcpreference.py records24 query/parser/help cases and13 numeric
boundary cases. References: build/command-chcp-v1-reference.json and
build/command-chcp-ranges-v1-reference.json. Query prints
`Active code page: 437` plus CRLF. Valid numeric operands100..999 produce stderr
`NLSFUNC not installed` in the default fixture, even for437. Values outside the
range have a distinct range diagnostic; signs, nondecimal text and recorded
quoted forms have format diagnostics. Recorded help forms take precedence.
Comma-separated operands and semicolon forms have different measured outcomes.
All recorded cases preserve the preceding status7. The clone baseline differs
in29 fields across24 cases: build/chcp-before-validation-v1.json.

research/probes/codepageapireference.py retains an authored COM and source for
six direct calls. build/command-codepage-api-v1-reference.json records:
AX6601 returns active/system BX437/DX437, preserving AX6601/CX and clearing carry.
Two AX6602 requests (437 and850) fail1 with carry set in the absent-NLS fixture;
AX6600 and6603 do likewise. A final query still returns437/437. The exact AX/BX/
CX/DX/carry words are retained. Other registers/FLAGS and extended errors are not
captured. The fixture boots with FILES40 and no NLSFUNC or code-page driver.

## Installed-handler observations and original kernel implementation

The direct probe now accepts authored installed handlers returning AL0,1,2,65.
All receive a1400 installation query followed by1401 selection for each set.
Captured BX is the requested page; CX is preserved from the caller; DX is country1,
not the caller's DX. DS:SI points at NLS state: word+48 is system page437,
word+68 is country1 and word+6A is active page437. The successful authored handler
writes BX to+6A; a final query then reports active850/system437. Failed replies
leave the active page437. AL1/2/65 return those error codes with carry set. A
successful action returns AX1400 in these fixtures. These are controlled handler
observations, not execution of supplied NLSFUNC or a full table-update test.

The supplied assembly4AA3..4AF4 and saved helper4911 were reviewed before extension.
The assembly confirms the context offsets, delegation and special65 error metadata
path. Retained disassembly/provenance: build/codepage-analysis. The special metadata
is inferred from supplied bytes; extended-error queries have not yet been compared.

src/system.inc adds an original context and AH66 handler; kernel.s dispatches it.
Query returns the context active/system pages. Set delegates to an installed
handler rather than changing the page unconditionally. Unsupported subfunctions
and absent NLS return1; handler AL replies select success/error. The context exposes
the three measured words at their observed relative offsets. Its other fields
remain placeholders; real NLSFUNC compatibility and complete data tables remain
open. No recovered vendor source is compiled or supplied binary modified.
Earlier kernel/Makefile sources are under research/baselines/pre-codepage-api.

Candidate build/candidates/codepage-api-v1 matches30 requests across five profiles:
the default six requests and four installed-handler reply profiles, including all
recorded hook tuples and resulting state. tests/codepageapi.py compares captured
AX/BX/CX/DX/carry, requests and hook tuples. The five v2 validation reports retain
evidence hashes. Packaged boot/COPY/reboot and FAT12/FAT16 persistent writes pass;
all seven payloads match an independent isolated rebuild. COMMAND bytes remain
unchanged. Integration: build/codepage-api-integration-v1.json.

## CHCP frontend and command-level callbacks

Before frontend implementation, the saved whole2317 export was inspected again.
The existing2480/2469 parser and native range evidence were reused. Supplied
assembly2317..23A1 is retained under build/chcp-analysis with source/export/tool
hashes. Source and recovered vendor code remain separate.

chcpreference.py now authors an installed resident NLS hook for command-level
tests. It answers1400 as installed and1401 with0,1,2 or65. Successful replies
update the measured active-page context word; three requests select437,850,999,
and following CHCP queries display those values. Failure profiles retain437.
Native reply1 produces `Code page nnn not prepared for system`; reply2 reports
`Cannot open specified country information file`; reply65 produces
`Code page nnn not prepared for all devices`. All preserve preceding status7.
These12 cases use controlled callbacks, not supplied NLSFUNC or real device tables.

src/commandchcp.inc implements query, numeric validation, help and set delegation
through public services. It checks NLS installation before requesting AH6602,
queries the extended error after failure, and emits the measured diagnostics.
The numeric accumulator saturates after exceeding999 but still validates the
remaining characters, avoiding overflow acceptance. HELP, packaged README,
Makefile dependencies and the command table expose CHCP. Earlier sources are
retained under research/baselines/pre-command-chcp.

Sixteen additional parser probes found eleven differences in the first frontend,
retained in build/chcp-more-before-validation-v1.json. Corrections preserve the
measured leading/trailing diagnostic separators, distinguish embedded switches
and keywords, recognize adjacent equals/comma command delimiters, and handle
empty comma-separated operands. The corrected candidate
build/candidates/command-chcp-v2 matches65 shell cases:24 initial,13 boundaries,
16 extra parser cases and12 installed-hook cases. Comparisons use exact stdout,
stderr and full child status. tests/chcpinteractive.py separately exercises typed
query/set/range/help commands and preservation of status7 in the primary shell.
Packaged boot/COPY/reboot and43 earlier batch cases pass. Kernel bytes are
identical to codepage-api-v1; all seven payloads match an independent rebuild.
Evidence hashes: build/command-chcp-integration-v2.json.

## Remaining implementation evidence

The controlled callbacks constrain selected INT2F1400/1401 registers and state
transitions, not complete real-NLSFUNC semantics. Investigate country/casefold/
table updates, full context contents, rollback and driver interactions, arbitrary
register/FLAGS changes, carry/AL disagreement and extended errors. Extend command
and kernel comparisons with real NLSFUNC and device preparation. Full parser grammar,
all code pages, locale/DBCS and error recovery remain open. Kernel/COMMAND and
whole-program recovery remain unfinished.
