# SPDX-License-Identifier: GPL-3.0-only
"""Inventory INT 21h routing; routing is not behavioral conformance."""
import argparse
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def audit():
    source = ROOT / 'src/kernel.s'
    text = source.read_text()
    start = text.index('\nint21:\n')
    end = text.index('\n    call trace_unsupported', start)
    dispatch = text[start:end]
    labels = {}
    files = [source] + [ROOT / p for p in re.findall(r'^\.include "([^"]+)"', text, re.M)]
    for path in files:
        for line, body in enumerate(path.read_text().splitlines(), 1):
            match = re.match(r'^([A-Za-z_][A-Za-z_0-9]*):', body)
            if match:
                labels[match[1]] = {'path': str(path.relative_to(ROOT)), 'line': line}
    routes = {}
    for match in re.finditer(r'    cmp ah, (0x[0-9a-f]+|[0-9]+)\n    je (\w+)(?=\n|$)', dispatch):
        number = int(match[1], 0)
        target = match[2]
        if number in routes or target not in labels:
            raise ValueError('Duplicate service or unresolved handler: ' + match[0])
        routes[number] = {'handler': target, 'definition': labels[target],
                          'dispatch_line': text.count('\n', 0, start + match.start()) + 1}
    # Refuse to silently miss a newly introduced comparison style.
    if len(re.findall(r'^    cmp ah,', dispatch, re.M)) != len(routes):
        raise ValueError('Dispatcher shape changed; update this inventory parser')
    return {'scope': 'INT 21h AH routing only; no subfunction or conformance claim',
            'sources': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in files},
            'routed_count': len(routes),
            'services': [{'ah': f'{number:02X}',
                          'state': 'routed, partial/unverified' if number in routes else 'unrouted',
                          **routes.get(number, {})} for number in range(256)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'build/service-audit.json')
    args = parser.parse_args()
    result = audit()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(f"INT 21h: {result['routed_count']} AH routes; report: {args.output}")


if __name__ == '__main__':
    main()
