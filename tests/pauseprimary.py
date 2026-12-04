# SPDX-License-Identifier: GPL-3.0-only
"""Compare primary PAUSE Y/N UI, batch continuation, environment and status."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    for name in ('reference', 'actual', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    a = p.parse_args()
    old, new = [json.loads(x.read_text()) for x in (a.reference, a.actual)]
    differences = []
    for key, default in [('reply', 'Y'), ('nested', False), ('trigger', 'C'), ('direct', False)]:
        if old.get(key, default) != new.get(key, default):
            differences.append(dict(field=key))

    def crop(screen):
        screen = screen[screen.index('Press any key'):].rstrip()
        # Native's fixture PROMPT has no trailing blank; the clone's fixed
        # prompt has one. Both configured prompt prefixes are outside PAUSE UI.
        return re.sub(r'(?m)^(?:PREADY>|A>)[ ]?', '<prompt>', screen)

    for i, (before, after) in enumerate(zip(old['screens'], new['screens'], strict=True)):
        first, second = crop(before), crop(after)
        if first != second:
            differences.append(dict(field=f'screen{i}', expected=first, actual=second))
    final = crop(old['screens'][-1])
    assert 'status-seven' in final and 'status-high' not in final
    assert 'KEEP[survives]' in final
    resumed = 'parent-resume' if old.get('nested', False) else 'forbidden-resume'
    assert (resumed in final) == (not old.get('direct', False) and
        (old.get('trigger', 'C') != 'C' or old['reply'][-1].upper() == 'N'))
    vectors = 'break_vector_restored' in old and 'break_vector_restored' in new
    if vectors:
        for name, report in [('reference', old), ('actual', new)]:
            if not report['break_vector_restored']:
                differences.append(dict(field=name+'.break_vector_restored'))
    result = dict(status='failed' if differences else 'passed', differences=differences,
        vector_restoration_verified=vectors,
        evidence_sha256={str(x): hashlib.sha256(x.read_bytes()).hexdigest()
                        for x in (a.reference, a.actual)},
        limitations=['Recorded console primary batch cases only; startup text/prompts normalized',
                     'Redirected/device/custom handler, nested break, typeahead and full global state unverified'])
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'], len(differences), 'differences')
    if differences:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
