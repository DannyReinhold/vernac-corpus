#!/usr/bin/env python3
"""Part b: aggregate, repository, usecase, adapter families."""
import json
from gen_langcover_a import (DOMAINS, pick, make, vo_str, vo_int, enum_decl, suite, model, paths_for)

def fam_val_behavior(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']; qty, lo, hi, loerr, hierr = d['qty']
        meter = qty + 'Meter'
        main = model(ns, ['value ' + meter + '(int) validates {\n'
            '    require (self intValue >= ' + str(lo) + ') else ' + loerr + '.\n'
            '    require (self intValue <= ' + str(hi) + ') else ' + hierr + '.\n'
            '};\n',
            'value ' + meter + 'Pair(' + meter + ' first, ' + meter + ' second) behavior {\n'
            '    public int gapFrom(int base) {\n'
            '        return (self second intValue) - base.\n'
            '    }\n'
            '    public int plusBase(int base) {\n'
            '        return (self first intValue) + base.\n'
            '    }\n'
            '};\n'])
        a, b = lo + 1, hi - 1
        test = suite(ns, meter + 'Rules', [
            ('rejectsLow', '        expect ' + meter + '(' + str(lo - 1) + ') is invalid;\n'),
            ('readsFirst', '        given p = ' + meter + 'Pair(' + meter + '(' + str(a) + '), ' + meter + '(' + str(b) + '));\n        expect (p first intValue == ' + str(a) + ');\n'),
            ('readsSecond', '        given p = ' + meter + 'Pair(' + meter + '(' + str(a) + '), ' + meter + '(' + str(b) + '));\n        expect (p second intValue == ' + str(b) + ');\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + meter + ' as a value object '
            'wrapping an int between ' + str(lo) + ' and ' + str(hi) + ' inclusive, rejected with '
            + loerr + ' and ' + hierr + ' respectively, and ' + meter + 'Pair as a value object '
            'wrapping two ' + meter + ' values with behavior methods gapFrom(int base) returning '
            'the second reading minus base, and plusBase(int base) returning the first reading plus base.')
        m, t = paths_for(ns)
        make('exercise-lc-vbeh-%03d' % (k + 1), 'value-behavior-keyword-method', 'medium', d,
             {m: main, t: test}, ['rejectsLow', 'readsFirst', 'readsSecond'], body)

def fam_agg_basic(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        qtyname, lo, hi, loerr, hierr = d['qty']
        comp = 'headroom'
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_int(qtyname, None, lo, hi, loerr, hierr),
            'aggregate ' + aggname + '[' + aggid + '](' + qtyname + ' ' + capfield + ', mut ' + qtyname + ' load)\n'
            '    validates {\n'
            '        require (self load intValue) <= (self ' + capfield + ' intValue) else ' + overerr + '.\n'
            '    }\n'
            '    behavior {\n'
            '        modify void declareLoad(' + qtyname + ' load) vernac {\n'
            '            self load = load.\n'
            '        }\n'
            '        read int freeCapacity() {\n'
            '            return (self ' + capfield + ' intValue) - (self load intValue).\n'
            '        }\n'
            '    } list ' + aggname + 's;\n'])
        cap, l1, l2 = hi - 1, lo + 2, lo + 5
        test = suite(ns, aggname + 'Rules', [
            ('rejectsOverload', '        given a = ' + aggname + '(' + qtyname + '(' + str(cap) + '), ' + qtyname + '(' + str(l1) + '));\n'
             '        when a.declareLoad(' + qtyname + '(' + str(cap + 1) + ')) rejects ' + overerr + ';\n'
             '        expect a.load equals ' + qtyname + '(' + str(l1) + ');\n'),
            ('acceptsWithinCapacity', '        given a = ' + aggname + '(' + qtyname + '(' + str(cap) + '), ' + qtyname + '(' + str(l1) + '));\n'
             '        when a.declareLoad(' + qtyname + '(' + str(l2) + '));\n'
             '        expect a.load equals ' + qtyname + '(' + str(l2) + ');\n'),
            ('rejectsInvalid' + qtyname, '        expect ' + qtyname + '(' + str(lo - 1) + ') is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model the aggregate ' + aggname
            + ' keyed by ' + aggid + ' with a ' + capfield + ' and a mutable load, both of type '
            + qtyname + '. The invariant rejects a load above the ' + capfield + ' with ' + overerr
            + '. The behavior offers a modify operation declareLoad(' + qtyname + ' load) and a '
            'read operation freeCapacity() returning the difference between ' + capfield + ' and load. '
            + 'Also declare the collection ' + aggname + 's of ' + aggname + '.')
        m, t = paths_for(ns)
        make('exercise-lc-agg-%03d' % (k + 1), 'aggregate-invariant-modify', 'medium', d,
             {m: main, t: test}, ['rejectsOverload', 'acceptsWithinCapacity', 'rejectsInvalid' + qtyname], body)

def fam_agg_state(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']; state, consts = d['state']
        aggname, aggid = d['agg'][0], d['agg'][1]
        job = aggname.replace('Run', 'Flow').replace('Tray', 'Cycle')
        main = model(ns, ['id ' + aggid + ';\n',
            'value ' + state + ' = ' + ' | '.join(consts) + ';\n',
            'aggregate ' + job + '[' + aggid + '](mut ' + state + ') behavior {\n'
            '    modify void advance() {\n'
            '        self ' + state.lower()[0] + state[1:] + ' = ' + state + ' ' + consts[1] + '.\n'
            '    }\n'
            '    modify void close() {\n'
            '        self ' + state.lower()[0] + state[1:] + ' = ' + state + ' ' + consts[2] + '.\n'
            '    }\n'
            '};\n'])
        fname = state.lower()[0] + state[1:]
        test = suite(ns, job + 'Rules', [
            ('walksLifecycle', '        given j = ' + job + '(' + state + '.' + consts[0] + ');\n'
             '        given originalId = j.id;\n'
             '        when j.advance();\n'
             '        expect (j ' + fname + ' == ' + state + ' ' + consts[1] + ');\n'
             '        when j.close();\n'
             '        expect (j ' + fname + ' == ' + state + ' ' + consts[2] + ');\n'
             '        expect j.id equals originalId;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model the enumeration ' + state
            + ' with the values ' + ', '.join(consts) + ' and the aggregate ' + job + ' keyed by '
            + aggid + ' holding one mutable ' + state + '. The behavior offers modify operations '
            'advance() setting the state to ' + consts[1] + ' and close() setting it to ' + consts[2] + '.')
        m, t = paths_for(ns)
        make('exercise-lc-astate-%03d' % (k + 1), 'aggregate-state-machine', 'medium', d,
             {m: main, t: test}, ['walksLifecycle'], body)

def fam_agg_contained(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        entname, entid, entcoll, entqty, entmiss, entbudget = d['ent']
        qtyname, lo, hi, loerr, hierr = d['qty']
        cname, cblank = d['code']
        main = model(ns, [
            'id ' + aggid + ';\n', 'id ' + entid + ';\n',
            vo_str(cname, None, cblank),
            vo_int(qtyname, None, lo, hi, loerr, hierr),
            'entity ' + entname + '[' + entid + '](mut ' + qtyname + ' ' + entqty.lower() + ') behavior {\n'
            '    modify void change' + qtyname + '(' + qtyname + ' ' + entqty.lower() + ') vernac {\n'
            '        self ' + entqty.lower() + ' = ' + entqty.lower() + '.\n'
            '    }\n'
            '} list ' + entcoll + ';\n',
            'aggregate ' + aggname + '[' + aggid + '](' + cname + ' label, mut ' + entcoll + ' ' + entcoll.lower() + ')\n'
            '    validates {\n'
            '        require (self ' + entcoll.lower() + ' sumBy: [item | item ' + entqty.lower() + ' intValue]) <= ' + str(hi) + ' else ' + entbudget + '.\n'
            '    }\n'
            '    behavior {\n'
            '        modify void add' + entname + '(' + entname + ' item) vernac {\n'
            '            self ' + entcoll.lower() + ' = self ' + entcoll.lower() + ' plus: item.\n'
            '        }\n'
            '        modify void change' + entname + qtyname + '(' + entid + ' itemId, ' + qtyname + ' newValue) {\n'
            '            let found = self ' + entcoll.lower() + ' by: itemId.\n'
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
             '        expect item.' + entqty.lower() + ' equals ' + qtyname + '(' + str(v1) + ');\n'),
            ('changesKnown' + entname, '        given a = ' + aggname + '(' + cname + '(\"A\"), ' + entcoll + '());\n'
             '        given item = ' + entname + '(' + qtyname + '(' + str(v1) + '));\n'
             '        when a.add' + entname + '(item);\n'
             '        when a.change' + entname + qtyname + '(item.id, ' + qtyname + '(' + str(v2) + '));\n'
             '        expect item.' + entqty.lower() + ' equals ' + qtyname + '(' + str(v2) + ');\n'),
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model the entity ' + entname
            + ' keyed by ' + entid + ' with a mutable ' + qtyname + ' ' + entqty.lower()
            + ', declared with the collection ' + entcoll + '. Model the aggregate ' + aggname
            + ' keyed by ' + aggid + ' holding a ' + cname + ' label and the mutable contained '
            'collection ' + entcoll + '. The invariant rejects a total ' + entqty.lower()
            + ' above ' + str(hi) + ' with ' + entbudget + '. The behavior offers add' + entname
            + '(' + entname + ' item) and change' + entname + qtyname + '(' + entid + ' itemId, '
            + qtyname + ' newValue), which looks the item up by id and rejects an unknown id with ' + entmiss + '.')
        m, t = paths_for(ns)
        make('exercise-lc-acont-%03d' % (k + 1), 'aggregate-contained-entity', 'hard', d,
             {m: main, t: test}, ['rejectsUnknown' + entname, 'changesKnown' + entname, 'rejectsBlank' + cname], body)

def fam_agg_optional(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        notename = code + 'Note'
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(cname, None, cblank),
            'value ' + notename + '(String text) validates {\n'
            '    require !(self text isBlank) else Blank' + notename + '.\n'
            '};\n',
            'aggregate ' + aggname + '[' + aggid + '](' + cname + ' label, mut ' + notename + '? note) behavior {\n'
            '    modify void setNote(' + notename + ' note) vernac {\n'
            '        self note = note.\n'
            '    }\n'
            '    modify void clearNote() vernac {\n'
            '        self note = absent.\n'
            '    }\n'
            '    read String noteOrDash() {\n'
            '        return match (self note) {\n'
            '            present n => n text,\n'
            '            absent => \"-\"\n'
            '        }.\n'
            '    }\n'
            '};\n'])
        test = suite(ns, aggname + 'Rules', [
            ('clearsSeededNote', '        given a = ' + aggname + '(' + cname + '(\"A\"), ' + notename + '(\"seed\"));\n'
             '        when a.clearNote();\n'
             '        expect a.note is absent;\n'),
            ('setsAndClearsNote', '        given a = ' + aggname + '(' + cname + '(\"A\"), ' + notename + '(\"seed\"));\n'
             '        when a.setNote(' + notename + '(\"hi\"));\n'
             '        expect a.note is present;\n'
             '        when a.clearNote();\n'
             '        expect a.note is absent;\n'),
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ', ' + notename + ' as a '
            'value object wrapping a String named text rejecting blank input with Blank' + notename
            + ', and the aggregate ' + aggname + ' keyed by ' + aggid + ' with a ' + cname
            + ' label and a mutable optional ' + notename + ' note. The behavior offers setNote('
            + notename + ' note), clearNote() clearing the note with absent, and the read operation '
            'noteOrDash() returning the note text or a dash when absent.')
        m, t = paths_for(ns)
        make('exercise-lc-aopt-%03d' % (k + 1), 'aggregate-optional-field', 'medium', d,
             {m: main, t: test}, ['clearsSeededNote', 'setsAndClearsNote', 'rejectsBlank' + cname], body)
