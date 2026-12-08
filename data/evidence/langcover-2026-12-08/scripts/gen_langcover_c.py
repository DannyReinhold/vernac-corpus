#!/usr/bin/env python3
"""Part c: repositories, usecases, services, events, adapters, http."""
import json, re
from gen_langcover_a import pick, make, vo_str, vo_int, enum_decl, suite, model, paths_for
from gen_langcover_b import fam_val_behavior, fam_agg_optional

def derive(n):
    m = re.match(r'^([A-Z]+)(.*)$', n)
    if not m: return n
    up, rest = m.groups()
    if not rest: return up.lower()
    if len(up) == 1: return up.lower() + rest
    return up[:-1].lower() + up[-1] + rest

def fam_agg_basic(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        qtyname, lo, hi, loerr, hierr = d['qty']
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_int(qtyname, None, lo, hi, loerr, hierr),
            'aggregate ' + aggname + '[' + aggid + '](' + qtyname + ' capacity, mut ' + qtyname + ' carried)\n'
            '    validates {\n'
            '        require (self carried intValue) <= (self capacity intValue) else ' + overerr + '.\n'
            '    }\n'
            '    behavior {\n'
            '        modify void declareLoad(' + qtyname + ' newValue) vernac {\n'
            '            self carried = newValue.\n'
            '        }\n'
            '        read int freeCapacity() {\n'
            '            return (self capacity intValue) - (self carried intValue).\n'
            '        }\n'
            '    } list ' + aggname + 's;\n'])
        cap, l1, l2 = hi - 1, lo + 2, lo + 5
        test = suite(ns, aggname + 'Rules', [
            ('rejectsOverload', '        given a = ' + aggname + '(' + qtyname + '(' + str(cap) + '), ' + qtyname + '(' + str(l1) + '));\n'
             '        when a.declareLoad(' + qtyname + '(' + str(cap + 1) + ')) rejects ' + overerr + ';\n'
             '        expect a.carried equals ' + qtyname + '(' + str(l1) + ');\n'),
            ('acceptsWithinCapacity', '        given a = ' + aggname + '(' + qtyname + '(' + str(cap) + '), ' + qtyname + '(' + str(l1) + '));\n'
             '        when a.declareLoad(' + qtyname + '(' + str(l2) + '));\n'
             '        expect a.carried equals ' + qtyname + '(' + str(l2) + ');\n'),
            ('rejectsInvalid' + qtyname, '        expect ' + qtyname + '(' + str(lo - 1) + ') is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model the aggregate ' + aggname
            + ' keyed by ' + aggid + ' with a capacity and a mutable carried load, both of type '
            + qtyname + '. The invariant rejects a load above the capacity with ' + overerr
            + '. The behavior offers a modify operation declareLoad(' + qtyname + ' newValue) and a '
            'read operation freeCapacity() returning the difference between capacity and the carried load. '
            'Also declare the collection ' + aggname + 's of ' + aggname + '.')
        m, t = paths_for(ns)
        make('exercise-lc-agg-%03d' % (k + 1), 'aggregate-invariant-modify', 'medium', d,
             {m: main, t: test}, ['rejectsOverload', 'acceptsWithinCapacity', 'rejectsInvalid' + qtyname], body)

def fam_agg_contained(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        entname, entid, entcoll, entqty, entmiss, entbudget = d['ent']
        qtyname, lo, hi, loerr, hierr = d['qty']
        cname, cblank = d['code']
        ef = derive(entqty)
        main = model(ns, [
            'id ' + aggid + ';\n', 'id ' + entid + ';\n',
            vo_str(cname, None, cblank),
            vo_int(qtyname, None, lo, hi, loerr, hierr),
            'entity ' + entname + '[' + entid + '](mut ' + qtyname + ' ' + ef + ') behavior {\n'
            '    modify void change' + qtyname + '(' + qtyname + ' newValue) vernac {\n'
            '        self ' + ef + ' = newValue.\n'
            '    }\n'
            '} list ' + entcoll + ';\n',
            'aggregate ' + aggname + '[' + aggid + '](' + cname + ' label, mut ' + entcoll + ' ' + derive(entcoll) + ')\n'
            '    validates {\n'
            '        require (self ' + derive(entcoll) + ' sumBy: [item | item ' + ef + ' intValue]) <= ' + str(hi) + ' else ' + entbudget + '.\n'
            '    }\n'
            '    behavior {\n'
            '        modify void add' + entname + '(' + entname + ' item) vernac {\n'
            '            self ' + derive(entcoll) + ' = self ' + derive(entcoll) + ' plus: item.\n'
            '        }\n'
            '        modify void change' + entname + qtyname + '(' + entid + ' itemId, ' + qtyname + ' newValue) {\n'
            '            let found = self ' + derive(entcoll) + ' by: itemId.\n'
            '            let item = found orReject: ' + entmiss + '.\n'
            '            item change' + qtyname + ': newValue.\n'
            '        }\n'
            '    } list ' + aggname + 's;\n'])
        v1, v2 = lo + 1, lo + 3
        test = suite(ns, aggname + 'Rules', [
            ('rejectsUnknown' + entname, '        given a = ' + aggname + '(' + cname + '(\"A\"), ' + entcoll + '());\n'
             '        given item = ' + entname + '(' + qtyname + '(' + str(v1) + '));\n'
             '        given other = ' + entname + '(' + qtyname + '(' + str(v2) + '));\n'
             '        when a.add' + entname + '(item);\n'
             '        when a.change' + entname + qtyname + '(other.id, ' + qtyname + '(' + str(v2) + ')) rejects ' + entmiss + ';\n'
             '        expect item.' + ef + ' equals ' + qtyname + '(' + str(v1) + ');\n'),
            ('changesKnown' + entname, '        given a = ' + aggname + '(' + cname + '(\"A\"), ' + entcoll + '());\n'
             '        given item = ' + entname + '(' + qtyname + '(' + str(v1) + '));\n'
             '        when a.add' + entname + '(item);\n'
             '        when a.change' + entname + qtyname + '(item.id, ' + qtyname + '(' + str(v2) + '));\n'
             '        expect item.' + ef + ' equals ' + qtyname + '(' + str(v2) + ');\n'),
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model the entity ' + entname
            + ' keyed by ' + entid + ' with a mutable ' + qtyname + ' ' + ef
            + ', declared with the collection ' + entcoll + '. Model the aggregate ' + aggname
            + ' keyed by ' + aggid + ' holding a ' + cname + ' label and the mutable contained '
            'collection ' + entcoll + '. The invariant rejects a total ' + ef
            + ' above ' + str(hi) + ' with ' + entbudget + '. The behavior offers add' + entname
            + '(' + entname + ' item) and change' + entname + qtyname + '(' + entid + ' itemId, '
            + qtyname + ' newValue), which looks the item up by id and rejects an unknown id with ' + entmiss + '.')
        m, t = paths_for(ns)
        make('exercise-lc-acont-%03d' % (k + 1), 'aggregate-contained-entity', 'hard', d,
             {m: main, t: test}, ['rejectsUnknown' + entname, 'changesKnown' + entname, 'rejectsBlank' + cname], body)

def fam_repo_where(off):
    variants = [
        lambda a, q, s, cf, qf, sf, alias: ('    find ' + a + 's by' + s + '(' + s + ' ' + derive(s) + ')\n'
            '        where ' + sf + ' = :' + derive(s) + ' order by createdAt asc;\n'),
        lambda a, q, s, cf, qf, sf, alias: ('    find ' + a + 's inRange(' + q + ' minimum, ' + q + ' maximum)\n'
            '        where ' + qf + ' >= :minimum and ' + qf + ' <= :maximum order by createdAt desc;\n'),
        lambda a, q, s, cf, qf, sf, alias: ('    find ' + a + 's without' + alias + '()\n'
            '        where ' + derive(alias) + ' is absent;\n'),
        lambda a, q, s, cf, qf, sf, alias: ('    find ' + a + 's matching(' + s + ' ' + derive(s) + ', String needle)\n'
            '        where ' + sf + ' = :' + derive(s) + ' and ' + cf + ' contains :needle order by createdAt asc;\n'),
        lambda a, q, s, cf, qf, sf, alias: ('    find ' + a + 's excluding(' + s + ' ' + derive(s) + ')\n'
            '        where not (' + sf + ' = :' + derive(s) + ');\n'),
        lambda a, q, s, cf, qf, sf, alias: ('    find ' + a + 's byPrefix(String prefix)\n'
            '        where ' + cf + ' starts with :prefix order by createdAt asc;\n'),
    ]
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        qtyname, lo, hi, loerr, hierr = d['qty']
        state, consts = d['state']
        cname, cblank = d['code']
        aname = code + 'Alias'
        cf, qf, sf, af = derive(code), derive(qtyname), derive(state), derive(aname)
        finds = ''.join(variants[(k + j) % len(variants)](aggname, qtyname, state, cf, qf, sf, aname) for j in range(4))
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(code, None, cblank),
            vo_int(qtyname, None, lo, hi, loerr, hierr),
            enum_decl(state, consts),
            'aggregate ' + aggname + '[' + aggid + '](' + code + ' ' + cf + ', ' + code + '? ' + af + ', '
            + qtyname + ' ' + qf + ', ' + state + ' ' + sf + ') list ' + aggname + 's;\n',
            'repository ' + aggname + 'Repository for ' + aggname + ' {\n' + finds + '};\n'])
        test = suite(ns, aggname + 'RepoRules', [
            ('rejectsBlank' + code, '        expect ' + code + '(\" \") is invalid;\n'),
            ('rejectsExtreme' + qtyname, '        expect ' + qtyname + '(' + str(hi + 1) + ') is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + code + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ', ' + qtyname + ' as a value '
            'object wrapping an int between ' + str(lo) + ' and ' + str(hi) + ' with ' + loerr
            + ' and ' + hierr + ', the enumeration ' + state + ' with the values ' + ', '.join(consts)
            + ', and the aggregate ' + aggname + ' keyed by ' + aggid + ' with a ' + cf + ', an '
            'optional alias field ' + af + ', a ' + qf + ' and a ' + sf + '. Add a repository with four find '
            'methods using declarative where-predicates (equality, range, absence, contains, negation or prefix).')
        m, t = paths_for(ns)
        make('exercise-lc-rw-%03d' % (k + 1), 'repository-declarative-search', 'medium', d,
             {m: main, t: test}, ['rejectsBlank' + code, 'rejectsExtreme' + qtyname], body)

def fam_repo_single(off):
    for k, d in enumerate(pick(off, 8)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        qtyname, lo, hi, loerr, hierr = d['qty']
        cname, cblank = d['code']
        cf, qf = derive(code), derive(qtyname)
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(cname, None, cblank),
            vo_int(qtyname, None, lo, hi, loerr, hierr),
            'aggregate ' + aggname + '[' + aggid + '](' + cname + ' ' + cf + ', ' + qtyname + ' ' + qf + ') list ' + aggname + 's;\n',
            'repository ' + aggname + 'Repository for ' + aggname + ' {\n'
            '    find ' + aggname + '? uniquely' + cname + '(' + cname + ' ' + cf + ')\n'
            '        where ' + cf + ' = :' + cf + ';\n\n'
            '    find ' + aggname + 's above' + qtyname + '(' + qtyname + '? minimum)\n'
            '        where ' + qf + ' > :minimum when present order by createdAt asc;\n'
            '};\n'])
        test = suite(ns, aggname + 'SingleRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ', ' + qtyname + ' as a value '
            'object wrapping an int between ' + str(lo) + ' and ' + str(hi) + ', and the aggregate '
            + aggname + ' keyed by ' + aggid + ' with a ' + cf + ' and a ' + qf
            + '. Add a repository with an optional-singleton find by ' + cf
            + ' and a find with an optional filter parameter applied when present.')
        m, t = paths_for(ns)
        make('exercise-lc-rs-%03d' % (k + 1), 'repository-optional-singleton', 'medium', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)

def fam_repo_page(off):
    for k, d in enumerate(pick(off, 8)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        qtyname, lo, hi, loerr, hierr = d['qty']
        state, consts = d['state']
        cname, cblank = d['code']
        sf = derive(state)
        counted = ' counting' if k % 2 == 0 else ''
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(cname, None, cblank),
            enum_decl(state, consts),
            'aggregate ' + aggname + '[' + aggid + '](' + cname + ' ' + derive(code) + ', ' + state + ' ' + sf + ') list ' + aggname + 's;\n',
            'repository ' + aggname + 'Repository for ' + aggname + ' {\n'
            '    find offset ' + aggname + 's with' + state + '(' + state + ' ' + sf + ')\n'
            '        where ' + sf + ' = :' + sf + ' order by createdAt desc, id asc' + counted + ';\n\n'
            '    find cursor ' + aggname + 's following' + state + '(' + state + ' ' + sf + ')\n'
            '        where ' + sf + ' = :' + sf + ' order by createdAt desc, id asc;\n'
            '};\n'])
        test = suite(ns, aggname + 'PageRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ', the enumeration ' + state
            + ' with the values ' + ', '.join(consts) + ', and the aggregate ' + aggname
            + ' keyed by ' + aggid + ' with a ' + derive(code) + ' and a ' + sf
            + '. Add a repository with an offset query' + (', counted,' if counted else '')
            + ' and a cursor query, both ordered by createdAt desc and id asc.')
        m, t = paths_for(ns)
        make('exercise-lc-rp-%03d' % (k + 1), 'repository-offset-cursor-pagination', 'hard', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)
