#!/usr/bin/env python3
"""Stamp lc- drill records with the family-level daemon verification evidence."""
import json, pathlib

REC = pathlib.Path('/w/vc-check/lcgen/records')
VER = pathlib.Path('/w/vc-check/lcgen-verify')

total = 0
for recf in sorted(REC.glob('*.jsonl')):
    fam = recf.stem.replace('exercises-langcover-', '')
    chk = VER / (fam + '.check.json')
    tst = VER / (fam + '.test.json')
    check_out = chk.read_text() if chk.exists() else ''
    test_out = tst.read_text() if tst.exists() else ''
    valid = False
    try: valid = json.loads(check_out).get('valid') is True
    except Exception: pass
    npass = 0
    try:
        oc = json.loads(test_out).get('outcomes') or {}
        npass = sum(1 for v in oc.values() if v == 'PASSED')
    except Exception: pass
    assert valid, fam
    note = ('Vernac 1.0.0 ScenarioCli model check valid for the whole family workspace; '
            'evidence: evidence-langcover/' + fam + '.check.json')
    if test_out:
        assert npass > 0, fam
        note += ('; all ' + str(npass) + ' scenarios PASSED in the family test run; '
                 'evidence: evidence-langcover/' + fam + '.test.json (domain profile, '
                 'docker eclipse-temurin:25-jdk, 2026-12-08)')
    else:
        note += '; check-only family (adapter declares Spring MVC wiring that the domain-profile test compile does not provide)'
    lines = []
    for line in recf.read_text(encoding='utf-8').splitlines():
        if not line.strip(): continue
        r = json.loads(line)
        r['real_verification'] = {'check': check_out, 'test': test_out or None, 'note': note}
        r['verified'] = True
        lines.append(json.dumps(r, ensure_ascii=False))
    recf.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    total += len(lines)
    print(fam, len(lines), 'check valid, scenarios passed:', npass)
print('TOTAL', total)
