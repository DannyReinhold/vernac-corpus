#!/usr/bin/env python3
"""Part d: usecases, services, events, adapters, DTOs, REST, HTTP, uniqueness, collections, multi-file."""
import json, re
from gen_langcover_a import pick, make, vo_str, vo_int, enum_decl, suite, model, paths_for
from gen_langcover_c import derive

def fam_uc_native(off):
    for k, d in enumerate(pick(off, 10)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        cf = derive(code)
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(cname, None, cblank),
            'aggregate ' + aggname + '[' + aggid + '](' + cname + ' ' + cf + ') list ' + aggname + 's;\n',
            'repository ' + aggname + 'Repository for ' + aggname + ' {\n'
            '    find ' + aggname + '? with' + cname + '(' + cname + ' ' + cf + ')\n'
            '        where ' + cf + ' = :' + cf + ';\n'
            '};\n',
            'usecase Create' + aggname + '(' + cname + ' ' + cf + ') returns ' + aggid
            + ' uses ' + aggname + 'Repository ' + derive(aggname) + 's behavior {\n'
            '    execute {\n'
            '        let item = ' + aggname + ' ' + cf + ': ' + cf + '.\n'
            '        ' + derive(aggname) + 's save: item.\n'
            '        return item id.\n'
            '    }\n'
            '};\n',
            'usecase IdOf' + cname + '(' + cname + ' ' + cf + ') returns ' + aggid + '? uses '
            + aggname + 'Repository ' + derive(aggname) + 's behavior {\n'
            '    execute java {\n'
            '        return self.' + derive(aggname) + 's().with' + cname + '(' + cf + ').map(' + aggname + '::id);\n'
            '    }\n'
            '};\n'])
        test = suite(ns, aggname + 'UcRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ', the aggregate ' + aggname
            + ' keyed by ' + aggid + ' with a ' + cf + ', and a repository with a find-all and an '
            'optional-singleton find by ' + cf + '. Add the usecase Create' + aggname + '(' + cname
            + ' ' + cf + ') returning ' + aggid + ', which constructs the aggregate, saves it and '
            'returns its id, and the usecase IdOf' + cname + '(' + cname + ' ' + cf + ') returning '
            + aggid + '? via a Java body using the repository.')
        m, t = paths_for(ns)
        make('exercise-lc-uc-%03d' % (k + 1), 'usecase-native-execute', 'medium', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)

def fam_uc_result(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        cf = derive(code)
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(cname, None, cblank),
            'usecase Open' + aggname + '(' + cname + ' ' + cf + ') returns (' + aggid + ' ' + derive(aggid) + ', ' + cname + ' echo) behavior {\n'
            '    execute java {\n'
            '        return Result.of(' + aggid + '.create(), ' + cf + ');\n'
            '    }\n'
            '};\n'])
        test = suite(ns, aggname + 'ResultRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ' and the usecase Open'
            + aggname + '(' + cname + ' ' + cf + ') returning a compound Result with the fields '
            + derive(aggid) + ' and echo, implemented with a Java body constructing Result.of('
            + aggid + '.create(), ' + cf + ').')
        m, t = paths_for(ns)
        make('exercise-lc-ucr-%03d' % (k + 1), 'usecase-compound-result', 'medium', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)

def fam_service(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        cf = derive(code)
        verdict = 'Verdict' + d['key'].capitalize()
        vconst = ['ACCEPTED', 'REJECTED']
        main = model(ns, [
            vo_str(cname, None, cblank),
            enum_decl(verdict, vconst),
            'service ' + aggname + 'Guard behavior {\n'
            '    public ' + verdict + ' accepts(' + cname + ' ' + cf + ') {\n'
            '        require !(' + cf + ' string isBlank) else ' + cblank + '.\n'
            '        return ' + verdict + ' ACCEPTED.\n'
            '    }\n'
            '};\n',
            'usecase Check' + cname + '(' + cname + ' ' + cf + ') returns ' + verdict + ' uses '
            + aggname + 'Guard guard behavior {\n'
            '    execute java {\n'
            '        return self.guard().accepts(' + cf + ');\n'
            '    }\n'
            '};\n'])
        test = suite(ns, aggname + 'SvcRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ' and the enumeration '
            + verdict + ' with the values ACCEPTED and REJECTED. Add a service ' + aggname
            + 'Guard with the operation accepts(' + cname + ' ' + cf + ') that requires a non-blank '
            + cf + ' and returns ' + verdict + ' ACCEPTED, and the usecase Check' + cname + '('
            + cname + ' ' + cf + ') returning the verdict via a Java body calling the service.')
        m, t = paths_for(ns)
        make('exercise-lc-svc-%03d' % (k + 1), 'service-operation', 'medium', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)

def fam_event_listener(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        cf = derive(code)
        ev = cname + 'Recorded'
        main = model(ns, [
            vo_str(cname, None, cblank),
            'recorded event ' + ev + '(' + cname + ' ' + cf + ');\n',
            'port ' + cname + 'Index {\n'
            '    void store(' + cname + ' ' + cf + ');\n'
            '}\n',
            'adapter Memory' + cname + 'Index implements ' + cname + 'Index {\n'
            '    behavior {\n'
            '        public void store(' + cname + ' ' + cf + ') {\n'
            '            require !(' + cf + ' string isBlank) else ' + cblank + '.\n'
            '        }\n'
            '    }\n'
            '};\n',
            'synchronous listener Update' + cname + 'Index on ' + ev + ' uses ' + cname + 'Index index behavior {\n'
            '    execute {\n'
            '        index store: (event ' + cf + ').\n'
            '    }\n'
            '};\n'])
        test = suite(ns, ev + 'Rules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ' and the recorded event '
            + ev + '(' + cname + ' ' + cf + '). Add the port ' + cname + 'Index with store(' + cname
            + ' ' + cf + '), an adapter implementing it with a native body requiring a non-blank '
            + cf + ', and a synchronous listener on ' + ev + ' that stores the event payload through the port.')
        m, t = paths_for(ns)
        make('exercise-lc-ev-%03d' % (k + 1), 'event-port-listener', 'hard', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)

def fam_port_config(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        cname, cblank = d['code']
        cf = derive(cname)
        main = model(ns, [
            vo_str(cname, None, cblank),
            'port ' + cname + 'Sender {\n'
            '    void send(' + cname + ' ' + cf + ');\n'
            '}\n',
            'adapter Http' + cname + 'Sender implements ' + cname + 'Sender {\n'
            '    configuration {\n'
            '        String endpoint from "' + ns + '.sender.endpoint";\n'
            '    }\n'
            '    behavior {\n'
            '        public void send(' + cname + ' ' + cf + ') {\n'
            '            require !(' + cf + ' string isBlank) else ' + cblank + '.\n'
            '        }\n'
            '    }\n'
            '};\n'])
        test = suite(ns, cname + 'CfgRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + '. Add the port ' + cname
            + 'Sender with send(' + cname + ' ' + cf + ') and an adapter implementing it with a '
            'configuration member endpoint from the property key "' + ns + '.sender.endpoint" '
            'and a native body requiring a non-blank ' + cf + '.')
        m, t = paths_for(ns)
        make('exercise-lc-pc-%03d' % (k + 1), 'port-adapter-configuration', 'medium', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)

def fam_dto_patch(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        main = model(ns, [
            'port PatchSink' + d['key'].capitalize() + ' {\n'
            '    void flush();\n'
            '}\n',
            'adapter LocalPatchSink' + d['key'].capitalize() + ' implements PatchSink' + d['key'].capitalize() + ' {\n'
            '    schema Update(patch String? text);\n'
            '    schema Summary(patch int? length);\n'
            '    mapping summarize: Summary <- Update {\n'
            '        return Summary length: (match (source text) {\n'
            '            set text => Patch set: (text length),\n'
            '            clear => Patch clear,\n'
            '            unchanged => Patch unchanged\n'
            '        }).\n'
            '    }\n'
            '    behavior {\n'
            '        public void flush() {\n'
            '            require true else FlushRejected' + d['key'].capitalize() + '.\n'
            '        }\n'
            '    }\n'
            '};\n'])
        test = suite(ns, 'PatchRules' + d['key'].capitalize(), [
            ('rejectsNothing', '        expect true;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, add the port PatchSink'
            + d['key'].capitalize() + ' with flush() and an adapter implementing it with the PATCH '
            'schema Update(patch String? text), the schema Summary(patch int? length) and a '
            'computed mapping summarize matching the patch text into a Patch length field with '
            'set, clear and unchanged arms.')
        m, t = paths_for(ns)
        make('exercise-lc-dto-%03d' % (k + 1), 'dto-patch-mapping', 'hard', d,
             {m: main}, [], body, has_test=False)

def fam_rest_out(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        cf = derive(cname)
        sku = cname + 'Sku'
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(sku, None, 'Blank' + sku),
            'port ' + cname + 'CatalogApi {\n'
            '    ' + sku + ' fetch' + cname + '(' + aggid + ' ' + derive(aggid) + ');\n'
            '}\n',
            'adapter ' + cname + 'CatalogClient implements ' + cname + 'CatalogApi {\n'
            '    configuration {\n'
            '        URI catalogBase from "' + ns + '.catalog.base";\n'
            '    }\n'
            '    rest {\n'
            '        client http;\n'
            '        base catalogBase;\n'
            '        ' + sku + ' fetch' + cname + '(' + aggid + ' ' + derive(aggid) + ') {\n'
            '            GET "/items/{id}";\n'
            '            path "id" <- ' + derive(aggid) + ';\n'
            '            response ' + sku + 'Dto using to' + sku + ';\n'
            '        }\n'
            '    }\n'
            '    schema ' + sku + 'Dto(String sku);\n'
            '    mapping to' + sku + ': ' + sku + ' <- ' + sku + 'Dto {\n'
            '        string <- source.sku;\n'
            '    }\n'
            '};\n'])
        test = suite(ns, cname + 'RestRules', [
            ('rejectsBlank' + sku, '        expect ' + sku + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + sku + ' as a value object '
            'wrapping a String rejecting blank input with Blank' + sku + '. Add the port ' + cname
            + 'CatalogApi with fetch' + cname + '(' + aggid + ' ' + derive(aggid) + ') and an '
            'outbound REST adapter with a configured base URI from the property key "' + ns
            + '.catalog.base", a GET route /items/{id} with a path binding, the response schema '
            + sku + 'Dto and a mapping to ' + sku + '.')
        m, t = paths_for(ns)
        make('exercise-lc-rest-%03d' % (k + 1), 'rest-outbound-adapter', 'hard', d,
             {m: main, t: test}, ['rejectsBlank' + sku], body)

def fam_http_in(off):
    for k, d in enumerate(pick(off, 8)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        cf = derive(code)
        main = model(ns, [
            'id ' + aggid + ';\n',
            vo_str(cname, None, cblank),
            'usecase Create' + aggname + '(' + cname + ' ' + cf + ') returns (' + aggid + ' ' + derive(aggid) + ', ' + cname + ' echo) behavior {\n'
            '    execute java {\n'
            '        return Result.of(' + aggid + '.create(), ' + cf + ');\n'
            '    }\n'
            '};\n',
            'adapter ' + aggname + 'Api inbound http uses Create' + aggname + ' create' + aggname + ' {\n'
            '    base "/api/' + d['key'] + 's";\n'
            '    create {\n'
            '        POST "/";\n'
            '        body Create' + aggname + 'Request;\n'
            '        execute create' + aggname + ' { ' + cf + ' <- body.' + cf + '; }\n'
            '        respond 201 ' + aggname + 'Response using toResponse;\n'
            '    }\n'
            '    schema Create' + aggname + 'Request(String ' + cf + ');\n'
            '    schema ' + aggname + 'Response(UUID id, String ' + cf + ');\n'
            '    mapping toResponse: ' + aggname + 'Response <- Create' + aggname + '.Result {\n'
            '        id <- source.' + derive(aggid) + ';\n'
            '        ' + cf + ' <- source.echo;\n'
            '    }\n'
            '};\n'])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + ' and the usecase Create'
            + aggname + '(' + cname + ' ' + cf + ') returning a compound Result with the fields '
            + derive(aggid) + ' and echo via a Java body. Add an inbound HTTP adapter exposing '
            'POST /api/' + d['key'] + 's that takes a JSON body with ' + cf + ', invokes the '
            'usecase and responds with 201 and a JSON object with id and ' + cf + '.')
        m, t = paths_for(ns)
        make('exercise-lc-http-%03d' % (k + 1), 'http-inbound-adapter', 'hard', d,
             {m: main}, [], body, has_test=False)

def fam_uniq_ref(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        owner = aggname + 'Owner'
        ownerid = owner + 'Id'
        cf = derive(code)
        main = model(ns, [
            'id ' + aggid + ';\n', 'id ' + ownerid + ';\n',
            vo_str(cname, None, cblank),
            'global aggregate ' + owner + '[' + ownerid + '](' + cname + ' ' + cf + ') list ' + owner + 's;\n',
            'repository ' + owner + 'Repository for ' + owner + ' {\n'
            '    find ' + owner + 's namedLike(String pattern)\n'
            '        where ' + cf + ' like :pattern order by createdAt asc;\n'
            '};\n',
            'global aggregate ' + aggname + '[' + aggid + '](unique ' + cname + ' ' + cf + ', '
            + ownerid + ' owner references ' + owner + ') list ' + aggname + 's;\n',
            'repository ' + aggname + 'Repository for ' + aggname + ' {\n'
            '    find ' + aggname + 's byOwner(' + ownerid + ' owner)\n'
            '        where owner = :owner order by createdAt asc;\n'
            '};\n'])
        test = suite(ns, aggname + 'UniqRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + cname + ' as a value object '
            'wrapping a String rejecting blank input with ' + cblank + '. Model the global '
            'aggregate ' + owner + ' keyed by ' + ownerid + ' with a repository find using a like '
            'pattern, and the global aggregate ' + aggname + ' keyed by ' + aggid + ' with a '
            'unique ' + cf + ' and an immutable ' + ownerid + ' owner reference to ' + owner
            + ', plus a repository find by owner.')
        m, t = paths_for(ns)
        make('exercise-lc-ur-%03d' % (k + 1), 'unique-id-references-global', 'hard', d,
             {m: main, t: test}, ['rejectsBlank' + cname], body)

def fam_collections(off):
    for k, d in enumerate(pick(off, 6)):
        ns = d['ns']
        qtyname, lo, hi, loerr, hierr = d['qty']
        meter = qtyname + 'Meter'
        coll = meter + 's'
        tagname = qtyname + 'Tag'
        main = model(ns, [
            'value ' + meter + '(int) validates {\n'
            '    require (self intValue >= ' + str(lo) + ') else ' + loerr + '.\n'
            '    require (self intValue <= ' + str(hi) + ') else ' + hierr + '.\n'
            '} list ' + coll + ' behavior {\n'
            '    public int total() {\n'
            '        return self sumBy: [item | item intValue].\n'
            '    }\n'
            '};\n',
            'value ' + tagname + '(String) set ' + tagname + 's;\n'])
        test = suite(ns, meter + 'CollRules', [
            ('buildsCollection', '        given ms = ' + coll + '(' + meter + '(' + str(lo + 1) + '), ' + meter + '(' + str(lo + 2) + '));\n        expect (ms size == 2);\n'),
            ('rejectsLow' + meter, '        expect ' + meter + '(' + str(lo - 1) + ') is invalid;\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, model ' + meter + ' as a value object '
            'wrapping an int between ' + str(lo) + ' and ' + str(hi) + ' rejected with ' + loerr
            + ' and ' + hierr + ', declared with the list collection ' + coll + ' whose behavior '
            'offers total() summing the readings, and the value object ' + tagname
            + ' wrapping a String with the set collection ' + tagname + 's.')
        m, t = paths_for(ns)
        make('exercise-lc-coll-%03d' % (k + 1), 'value-list-set-collections', 'medium', d,
             {m: main, t: test}, ['buildsCollection', 'rejectsLow' + meter], body)

def fam_multi_file(off):
    for k, d in enumerate(pick(off, 5)):
        ns = d['ns']
        aggname, aggid, code, qty, capfield, overerr = d['agg']
        cname, cblank = d['code']
        qtyname, lo, hi, loerr, hierr = d['qty']
        cf, qf = derive(code), derive(qtyname)
        m1, t = paths_for(ns)
        m2 = 'src/main/vernac/' + ns.replace('.', '/') + '/records.vernac'
        file1 = model(ns, [vo_str(cname, None, cblank), vo_int(qtyname, None, lo, hi, loerr, hierr)])
        file2 = model(ns, ['id ' + aggid + ';\n',
            'aggregate ' + aggname + '[' + aggid + '](' + cname + ' ' + cf + ', mut ' + qtyname + ' ' + qf + ') behavior {\n'
            '    modify void set' + qtyname + '(' + qtyname + ' ' + qf + ') vernac {\n'
            '        self ' + qf + ' = ' + qf + '.\n'
            '    }\n'
            '};\n'])
        test = suite(ns, aggname + 'SplitRules', [
            ('rejectsBlank' + cname, '        expect ' + cname + '(\" \") is invalid;\n'),
            ('acceptsSet' + qtyname, '        given a = ' + aggname + '(' + cname + '(\"A\"), ' + qtyname + '(' + str(lo + 1) + '));\n'
             '        when a.set' + qtyname + '(' + qtyname + '(' + str(lo + 3) + '));\n'
             '        expect a.' + qf + ' equals ' + qtyname + '(' + str(lo + 3) + ');\n'),
        ])
        body = ('In the ' + ns.replace('.', ' ') + ' domain, split the model across two files in '
            'the same namespace: the first declares ' + cname + ' as a value object wrapping a '
            'String rejecting blank input with ' + cblank + ' and ' + qtyname + ' as a value object '
            'wrapping an int between ' + str(lo) + ' and ' + str(hi) + '; the second declares the '
            'aggregate ' + aggname + ' keyed by ' + aggid + ' with a ' + cf + ' and a mutable '
            + qf + ' and a modify operation set' + qtyname + '.')
        make('exercise-lc-mf-%03d' % (k + 1), 'multi-file-same-namespace', 'medium', d,
             {m1: file1, m2: file2, t: test}, ['rejectsBlank' + cname, 'acceptsSet' + qtyname], body)
