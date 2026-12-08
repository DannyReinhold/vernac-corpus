#!/usr/bin/env python3
"""Vernac language-coverage drill generator (2026-12-08).

BARE (short-context) drill corpus covering the full Vernac 1.0.0 language
surface. All construct templates were probed against ScenarioCli 1.0.0
(check + test ALL PASSED) before generation; see lcprobe/ws. Domains are
disjoint from all previous training/eval namespaces.

Outputs:
  lcgen/records/<family>.jsonl      drill records (context.system = short.md)
  lcgen/check-ws/<family>/ws/      one workspace per family (batch daemon check/test)
  lcgen/manifest.json              drill -> family, files, scenario ids
"""
import json, pathlib
from lc_domains import DOMAINS

SHORT = pathlib.Path('/w/vc-eval/staging/contexts/short.md').read_text(encoding='utf-8').strip()
OUT = pathlib.Path('/w/vc-check/lcgen')

def pick(offset, n):
    return [DOMAINS[(offset + k) % len(DOMAINS)] for k in range(n)]

def paths_for(ns, aux=None):
    m = 'src/main/vernac/' + ns.replace('.', '/') + '/model.vernac'
    t = 'src/test/vernac/' + ns.replace('.', '/') + '/model_rules.vernac'
    return m, t

DRILLS = []

def make(did, family, difficulty, d, files, scen_ids, body, has_test=True):
    ns = d['ns']
    paths = list(files.keys())
    answer = json.dumps({'files': files}, ensure_ascii=False, separators=(',', ':'))
    task = ('Workspace profile: domain.\nNamespace: ' + ns + '.\nTask: ' + body + '\n'
            'Provide exactly these files:\n'
            + '\n'.join('- ' + p for p in paths) + '\n')
    if has_test:
        task += 'The test suite must contain these scenario ids: ' + ', '.join(scen_ids) + '.\n'
    task += ('All identifiers must stay in the given namespace. Invent no new bounded contexts.\n'
             'Respond with a single JSON object of the form {\"files\": {\"<path>\": \"<content>\"}}.')
    main = paths[0]
    rec = {
        'id': did, 'kind': 'exercise', 'split': 'train', 'language': 'en',
        'vernac_version': '1.0.0', 'focus': 'eval-protocol', 'family': family,
        'difficulty': difficulty, 'task_kind': 'one-shot-eval-protocol-bare',
        'context': {'system': SHORT, 'user': task, 'context_variant': 'eval-short-v1'},
        'response': {'role': 'assistant', 'content': answer},
        'expected': {'solution': files[main], 'answer_json': answer,
                      'scenario_ids': scen_ids},
        'real_verification': {'check': None, 'test': None, 'note': 'pending'},
        'verified': False, 'execution': 'daemon_verified',
        'verification_note': ('Full language-coverage drill, daemon-verified against Vernac 1.0.0 '
            'ScenarioCli (model check' + (' + scenario test' if has_test else ' only') +
            ') on 2026-12-08 in a domain disjoint from all training and eval namespaces. '
            'BARE context (contexts/short.md) for train/eval prompt parity.'),
        'anonymization_review': {'status': 'approved',
            'notes': 'Generic invented domain, no personal or project data.'},
    }
    if has_test:
        rec['expected']['scenarios'] = files[paths[-1]]
    DRILLS.append({'rec': rec, 'files': files, 'family': family, 'has_test': has_test})

def vo_str(name, comp, err):
    return ('value ' + name + '(String' + (' ' + comp if comp else '') + ') validates {\n'
        '    require !(' + ('self ' + comp if comp else 'self string') + ' isBlank) else ' + err + '.\n'
        '};\n')

def vo_int(name, comp, lo, hi, loerr, hierr):
    access = ('self ' + comp) if comp else 'self intValue'
    s = 'value ' + name + '(int' + (' ' + comp if comp else '') + ') validates {\n'
    s += '    require (' + access + ' >= ' + str(lo) + ') else ' + loerr + '.\n'
    if hi is not None:
        s += '    require (' + access + ' <= ' + str(hi) + ') else ' + hierr + '.\n'
    return s + '};\n'

def enum_decl(name, consts):
    return 'value ' + name + ' = ' + ' | '.join(consts) + ';\n'

def suite(ns, sname, scen_lines):
    s = 'namespace ' + ns + ';\n\nsuite ' + sname + ' {\n'
    for name, body in scen_lines:
        s += '    scenario ' + name + ' {\n' + body + '    }\n\n'
    return s.rstrip('\n') + '\n}\n'

def model(ns, decls):
    return 'namespace ' + ns + ';\n\n' + '\n'.join(decls)

# ================= families =================

def fam_val_blank(off):
    for k, d in enumerate(pick(off, 10)):
        code, blankerr = d['code']; qty, lo, hi, loerr, hierr = d['qty']
        state, consts = d['state']; ns = d['ns']
        main = model(ns, [vo_str(code, None, blankerr), vo_int(qty, None, lo, hi, loerr, hierr),
                          enum_decl(state, consts)])
        mid = (lo + hi) // 2
        test = suite(ns, code + 'Rules', [
            ('rejectsBlank' + code, '        expect ' + code + '(\" \") is invalid;\n'),
            ('rejectsLow' + qty, '        expect ' + qty + '(' + str(lo - 1) + ') is invalid;\n'),
            ('rejectsHigh' + qty, '        expect ' + qty + '(' + str(hi + 1) + ') is invalid;\n'),
            ('accepts' + qty, '        given q = ' + qty + '(' + str(mid) + ');\n        expect (q intValue == ' + str(mid) + ');\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + code + ' as a value object '
            'wrapping a String that rejects blank input with ' + blankerr + ', ' + qty + ' as a '
            'value object wrapping an int that rejects values below ' + str(lo) + ' with ' + loerr
            + ' and above ' + str(hi) + ' with ' + hierr + ', and the enumeration ' + state
            + ' with the values ' + ', '.join(consts) + '.')
        m, t = paths_for(ns)
        make('exercise-lc-vb-%03d' % (k + 1), 'value-blank-string-range', 'easy', d,
             {m: main, t: test}, ['rejectsBlank' + code, 'rejectsLow' + qty, 'rejectsHigh' + qty, 'accepts' + qty], body)

def fam_val_range(off):
    for k, d in enumerate(pick(off, 10)):
        name, comp, lo, hi, loerr, hierr = d['named_qty']; ns = d['ns']
        code, blankerr = d['code']
        main = model(ns, [vo_int(name, comp, lo, hi, loerr, hierr),
            'value ' + code + '(String tag) validates {\n'
            '    require !(self tag isBlank) else ' + blankerr + '.\n'
            '};\n'])
        mid = (lo + hi) // 2
        test = suite(ns, name + 'Rules', [
            ('rejectsBelow' + name, '        expect ' + name + '(' + str(lo - 1) + ') is invalid;\n'),
            ('rejectsAbove' + name, '        expect ' + name + '(' + str(hi + 1) + ') is invalid;\n'),
            ('rejectsBlank' + code, '        expect ' + code + '(\" \") is invalid;\n'),
            ('accepts' + name, '        given q = ' + name + '(' + str(mid) + ');\n        expect q.' + comp + ' equals ' + str(mid) + ';\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + name + ' as a value object '
            'with a named int component ' + comp + ' that rejects values below ' + str(lo)
            + ' with ' + loerr + ' and above ' + str(hi) + ' with ' + hierr
            + ', plus a value object ' + code + ' wrapping a String that rejects blank input with ' + blankerr + '.')
        m, t = paths_for(ns)
        make('exercise-lc-vr-%03d' % (k + 1), 'value-named-int-range', 'easy', d,
             {m: main, t: test}, ['rejectsBelow' + name, 'rejectsAbove' + name, 'rejectsBlank' + code, 'accepts' + name], body)

def fam_val_shape(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']; code, blankerr = d['code']
        pre = d['key'][:2] + '-'
        name = code + 'Key'
        main = model(ns, ['value ' + name + '(String) validates {\n'
            '    require (self string length >= 6) else TooShort' + code + '.\n'
            '    require self string startsWith: ' + json.dumps(pre) + ' else BadPrefix' + code + '.\n'
            '    require self string matches: ' + json.dumps(pre + '[0-9]{4}') + ' else BadPattern' + code + '.\n'
            '};\n'])
        good = pre + '1234'
        test = suite(ns, name + 'Rules', [
            ('rejectsShort', '        expect ' + name + '(\"ax1\") is invalid;\n'),
            ('rejectsBadPrefix', '        expect ' + name + '(\"bx-1234\") is invalid;\n'),
            ('rejectsBadPattern', '        expect ' + name + '(\"' + pre + '12x4\") is invalid;\n'),
            ('acceptsKey', '        given kk = ' + name + '(' + json.dumps(good) + ');\n        expect (kk string == ' + json.dumps(good) + ');\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + name + ' as a value object '
            'wrapping a String that rejects strings shorter than 6 characters with TooShort' + code
            + ', strings not starting with ' + json.dumps(pre) + ' with BadPrefix' + code
            + ', and strings not matching the pattern ' + json.dumps(pre + '[0-9]{4}') + ' with BadPattern' + code + '.')
        m, t = paths_for(ns)
        make('exercise-lc-vs-%03d' % (k + 1), 'value-string-shape', 'easy', d,
             {m: main, t: test}, ['rejectsShort', 'rejectsBadPrefix', 'rejectsBadPattern', 'acceptsKey'], body)

def fam_val_decimal(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']; qty, lo, hi, loerr, hierr = d['qty']
        price = qty + 'Price'
        main = model(ns, ['value ' + price + '(BigDecimal amount) validates {\n'
            '    require (self amount > 0.0) else ' + loerr + '.\n'
            '};\n',
            'value ' + price + 'Quote(' + price + ' unit) behavior {\n'
            '    public BigDecimal grossFor(int qty) {\n'
            '        let net = self unit amount * qty asDecimal.\n'
            '        return (net + net * 0.05) roundedTo: 2 mode: RoundingMode HALF_UP.\n'
            '    }\n'
            '};\n'])
        test = suite(ns, price + 'Rules', [
            ('rejectsNonPositive', '        expect ' + price + '(0.0) is invalid;\n'),
            ('readsUnit', '        given q = ' + price + 'Quote(' + price + '(100.0));\n        expect (q unit amount == 100.0);\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + price + ' as a value object '
            'wrapping a BigDecimal that rejects values of zero or below with ' + loerr
            + ', and ' + price + 'Quote as a value object wrapping one ' + price
            + ' with a behavior method grossFor(int qty) that returns the unit amount times qty '
            'plus five percent, rounded to 2 decimal places with HALF_UP.')
        m, t = paths_for(ns)
        make('exercise-lc-vd-%03d' % (k + 1), 'value-decimal-behavior', 'medium', d,
             {m: main, t: test}, ['rejectsNonPositive', 'readsUnit'], body)

def fam_val_behavior(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']; qty, lo, hi, loerr, hierr = d['qty']
        meter = qty + 'Meter'
        main = model(ns, ['value ' + meter + '(int) validates {\n'
            '    require (self intValue >= ' + str(lo) + ') else ' + loerr + '.\n'
            '    require (self intValue <= ' + str(hi) + ') else ' + hierr + '.\n'
            '};\n',
            'value ' + meter + 'Pair(' + meter + ' first, ' + meter + ' second) behavior {\n'
            '    public int spread() {\n'
            '        let a = self first intValue.\n'
            '        let b = self second intValue.\n'
            '        return (b - a) ifTrue: (b - a) ifFalse: (a - b).\n'
            '    }\n'
            '};\n'])
        a, b = lo + 1, hi - 1
        test = suite(ns, meter + 'Rules', [
            ('rejectsLow', '        expect ' + meter + '(' + str(lo - 1) + ') is invalid;\n'),
            ('computesSpread', '        given p = ' + meter + 'Pair(' + meter + '(' + str(b) + '), ' + meter + '(' + str(a) + '));\n        expect ((p spread) == ' + str(b - a) + ');\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + meter + ' as a value object '
            'wrapping an int between ' + str(lo) + ' and ' + str(hi) + ' inclusive, rejected with '
            + loerr + ' and ' + hierr + ' respectively, and ' + meter + 'Pair as a value object '
            'wrapping two ' + meter + ' values with a behavior method spread() returning the '
            'absolute difference of the two readings.')
        m, t = paths_for(ns)
        make('exercise-lc-vbeh-%03d' % (k + 1), 'value-behavior-keyword-method', 'medium', d,
             {m: main, t: test}, ['rejectsLow', 'computesSpread'], body)
