# SPDX-License-Identifier: GPL-3.0-only
"""Track the complete supplied PC DOS distribution catalog as replacement scope."""
import collections
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROW = re.compile(r'^(\S+)\s+(\S+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+)$')
PROGRAM_SUFFIXES = {'.COM', '.EXE', '.BAT', '.RX', '.EXP'}
PARTIAL = {
    'FDISK.COM': ('src/utils/fdisk.c', 'Original FDISK.EXE reporting, disk1 primary/extended/new-logical creation, active/primary/empty-extended/non-DOS deletion; supplied disk/timing and fresh-boot chain comparisons, original MBR loader; existing logical edits/logical deletion/full compatibility incomplete'),
    'FORMAT.COM': ('src/utils/format.c', 'Original FORMAT.EXE prototype:1.44MB floppy quick/full and volume label; paired filesystem tests pass; hard disks/options and diagnostic integration incomplete'),
    'FC.EXE': ('src/utils/fc.c', 'Watcom-built binary/text-window and wildcard-template subsets with PC DOS stream/status probes; full options and compatibility incomplete'),
    'FIND.EXE': ('src/utils/find.c', 'Watcom-built file/redirected-input, wildcards, /S and help with PC DOS stream/status probes; keyboard input and full compatibility incomplete'),
    'COMMAND.COM': ('src/command.s', 'Original independent primary command interpreter; full PC DOS shell compatibility incomplete'),
    'IBMBIO.COM': ('src/boot.s', 'Original floppy boot path; full BIOS/device subsystem absent'),
    'IBMDOS.COM': ('src/kernel.s', 'Original KERNEL.SYS with tested DOS API subsets; compatibility incomplete'),
    'SETUP.COM': ('src/setup.c', 'Original SETUP.EXE installs a floppy copy; full PC DOS setup behavior absent'),
}


def main():
    source = ROOT / 'DOS/FILES.TXT'
    data = source.read_bytes()
    installed = collections.defaultdict(list)
    for path in [*ROOT.glob('*'), *(ROOT / 'DOS').rglob('*')]:
        if path.is_file() and (path.parent == ROOT or path.is_relative_to(ROOT / 'DOS')):
            installed[path.name.upper()].append(str(path.relative_to(ROOT)))
    rows = []
    for line_number, line in enumerate(data.decode('ascii').splitlines(), 1):
        match = ROW.match(line)
        if not match:
            assert not line.strip() or line.startswith(('FILENAME', '---')), (line_number, line)
            continue
        name, bundle, disk, size, directory, description = match.groups()
        suffix = pathlib.Path(name).suffix.upper()
        role = ('program/script' if suffix in PROGRAM_SUFFIXES else
                'driver/system-data' if suffix == '.SYS' else 'supporting-file')
        partial = PARTIAL.get(name)
        rows.append({'name': name, 'bundle': bundle, 'source_disk': int(disk),
                     'vendor_catalog_size': int(size), 'vendor_directory': directory,
                     'description': description, 'catalog_line': line_number,
                     'role': role, 'supplied_loose_files': sorted(installed.get(name, [])),
                     'replacement_status': 'partial' if partial else 'not implemented',
                     'original_source': partial[0] if partial else None,
                     'limitations': partial[1] if partial else 'No original replacement implementation or conformance evidence recorded'})
    counts = collections.Counter(row['role'] for row in rows)
    report = {'scope': 'All programs bundled with PC DOS 2000, including optional bundles and their supporting files',
              'source': 'DOS/FILES.TXT', 'source_sha256': hashlib.sha256(data).hexdigest(),
              'limits': ['Vendor catalog declarations do not prove all files are present or executable',
                         'Bundle rows are preserved, including duplicate filenames',
                         'Catalog sizes are vendor values, not measured binary sizes',
                         'SYS files include drivers and system data; roles need individual investigation',
                         'No bundled replacement is declared complete by this catalog',
                         'Files missing from the vendor catalog and shell builtins require a separate audit'],
              'counts': dict(counts), 'items': rows}
    (ROOT / 'research/program-catalog.json').write_text(json.dumps(report, indent=2) + '\n')
    lines = ['# Bundled-program completion checklist', '',
             'The active goal includes original replacements for **all programs bundled',
             'with PC DOS 2000**, including optional bundles. Supporting drivers, scripts,',
             'configuration and help resources remain part of the required distribution.',
             'The supplied IBM binaries are research inputs, not replacement deliverables.', '',
             f'The vendor catalog lists **{len(rows)} bundle entries**: ' +
             ', '.join(f'{value} {key}' for key, value in counts.items()) + '.',
             'Duplicate names across bundles are retained. No program is declared complete.', '',
             'Rebuild this checklist with `python3 tools/programcatalog.py`.',
             '`program-catalog.json` retains every entry, source line, declared size,',
             'loose-file availability and implementation status. Missing loose files may',
             'still be packed in supplied installation media; absence is not established.', '',
             'The program/script and driver/system-data candidates follow. A SYS extension',
             'alone does not establish a device driver. Per-program behavior, options,',
             'error cases, dependencies and compatibility tests are still required.', '',
             '| Bundle | Program or system file | Status | Catalog line |',
             '| --- | --- | --- | --- |']
    for row in rows:
        if row['role'] != 'supporting-file':
            lines.append(f"| {row['bundle']} | {row['name']} | {row['replacement_status']} | {row['catalog_line']} |")
    lines += ['', '## Distribution completion requirements', '',
              'Every program needs an original implementation, compatible user-visible',
              'behavior backed by reference observations, a modern DOS-open-source-compiler',
              'build, and inclusion in the setup disk payload with its required resources.',
              'The setup installer must deploy the complete set. Existing kernel probes and',
              'the initial floppy-copy installer do not fulfill these program requirements.',
              'Shell builtins, additional media-only files, DOS-hosted build validation and',
              'the existing DOS/Windows acceptance gates also remain open.', '']
    (ROOT / 'research/PROGRAMS.md').write_text('\n'.join(lines))
    print(f'Catalogued {len(rows)} vendor entries: {dict(counts)}; no complete replacements claimed')


if __name__ == '__main__':
    main()
