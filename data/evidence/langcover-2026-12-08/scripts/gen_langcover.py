#!/usr/bin/env python3
"""Driver: build the lc- language-coverage corpus (records + batch workspaces)."""
import json, pathlib, collections
import gen_langcover_a as A
import gen_langcover_b as B
import gen_langcover_c as C
import gen_langcover_d as D
from gen_langcover_a import DRILLS, OUT

A.fam_val_blank(0)
A.fam_val_range(3)
A.fam_val_shape(7)
A.fam_val_decimal(11)
B.fam_val_behavior(15)
B.fam_agg_state(2)
B.fam_agg_optional(5)
C.fam_agg_basic(0)
C.fam_agg_contained(4)
C.fam_repo_where(8)
C.fam_repo_single(13)
C.fam_repo_page(17)
D.fam_uc_native(1)
D.fam_uc_result(6)
D.fam_service(10)
D.fam_event_listener(14)
D.fam_port_config(18)
D.fam_dto_patch(21)
D.fam_rest_out(0)
D.fam_http_in(4)
D.fam_uniq_ref(9)
D.fam_collections(12)
D.fam_multi_file(16)

def main():
    if OUT.exists():
        import shutil
        shutil.rmtree(OUT)
    (OUT / 'records').mkdir(parents=True)
    manifest = {}
    fams = collections.defaultdict(list)
    for dr in DRILLS:
        fams[dr['family']].append(dr)
    for fam, items in fams.items():
        recf = OUT / 'records' / ('exercises-langcover-' + fam + '.jsonl')
        with open(recf, 'w', encoding='utf-8') as fh:
            for dr in items:
                fh.write(json.dumps(dr['rec'], ensure_ascii=False) + '\n')
        ws = OUT / 'check-ws' / fam / 'ws'
        for dr in items:
            for path, content in dr['files'].items():
                fp = ws / path
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(content, encoding='utf-8')
        manifest[fam] = {
            'count': len(items),
            'has_test': any(dr['has_test'] for dr in items),
            'drills': [{'id': dr['rec']['id'], 'files': sorted(dr['files'].keys()),
                        'scenario_ids': dr['rec']['expected'].get('scenario_ids', []),
                        'has_test': dr['has_test']} for dr in items],
        }
        # sanity: answer json roundtrip
        for dr in items:
            parsed = json.loads(dr['rec']['response']['content'])
            assert parsed['files'] == dr['files'], dr['rec']['id']
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
    total = sum(m['count'] for m in manifest.values())
    print('families:', len(manifest), 'drills:', total)
    for fam, m in sorted(manifest.items()):
        print('%-32s %3d  test=%s' % (fam, m['count'], m['has_test']))

if __name__ == '__main__':
    main()
