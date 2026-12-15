"""Recount report/poster numbers from supplied saved results; no inference.
Usage: python verify_evidence.py PATH_TO_PROJECT_ROOT
"""
import sys,json,hashlib
from pathlib import Path
from collections import Counter
import numpy as np

root=Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
def js(p): return json.loads((root/p).read_text(encoding='utf-8'))
def rows(p):
    values=[json.loads(l) for l in (root/p).read_text(encoding='utf-8').splitlines() if l.strip()]
    indexed={v['uid']:v for v in values}
    assert len(indexed)==len(values)
    return indexed
split=js('data/splits/split_ids.json')['splits']
assert len(split['dev'])==128 and len(split['eval'])==299
assert not set(split['dev'])&set(split['eval'])
base='results/final_eval299_20261119_210500/'
expected={'dense':84,'dense_inline':111,'reply_phase_action_date':81,'reply_phase_action_date_inline':107}
qa={k:rows(base+'qa_'+k+'.jsonl') for k in expected}
for k,n in expected.items():
    assert set(qa[k])==set(split['eval'])
    assert sum(v['correct'] for v in qa[k].values())==n
a,b=qa['dense'],qa['dense_inline']
for uid in a:
    assert a[uid]['retrieved_ids']==b[uid]['retrieved_ids']
    assert len(a[uid]['retrieved_ids'])==10
trans=Counter((a[u]['correct'],b[u]['correct']) for u in a)
assert [trans[True,True],trans[False,True],trans[True,False],trans[False,False]]==[67,44,17,171]
summary=js('results/date_verification_20261121/summary.json')
for typ,group in summary['automated_by_type'].items():
    ids=[u for u in a if a[u]['question_type']==typ]
    assert [len(ids),sum(a[u]['correct'] for u in ids),sum(b[u]['correct'] for u in ids)]==[group['n'],group['raw'],group['annotation']]
rng=np.random.default_rng(299211)
samples=rng.multinomial(299,[17/299,44/299,238/299],size=50000)
ci=np.quantile((samples[:,1]-samples[:,0])*100/299,[.025,.975])
assert np.allclose(ci,summary['paired_95_ci_pp'])
rr=js('results/soft_rerank_20261118/analysis/summary.json')
assert [rr['methods'][k]['correct'] for k in ['bm25','dense','fusion','full']]==[41,44,41,41]
assert [rr['full_vs']['fusion'][k] for k in ['full_only','other_only']]==[4,4]
trace = js(base + 'annotation_trace.json')
exposure = {}
for raw, changed in [('dense', 277), ('reply_phase_action_date', 276)]:
    annotated = raw + '_inline'
    rows_with_dates = [row for row in trace if row['condition'] == annotated and row['annotations']]
    edited = {row['uid'] for row in rows_with_dates}
    assert len(edited) == changed
    original, updated = qa[raw], qa[annotated]
    for uid, before in original.items():
        after = updated[uid]
        assert before['retrieved_ids'] == after['retrieved_ids']
        if uid not in edited:
            assert all(before[key] == after[key] for key in ('agent_key', 'judge_key', 'correct'))
    exposure[raw] = {
        'edited': len(edited),
        'unedited': 299 - len(edited),
        'insertions': sum(len(row['annotations']) for row in rows_with_dates),
        'gains': sum(not original[uid]['correct'] and updated[uid]['correct'] for uid in edited),
        'losses': sum(original[uid]['correct'] and not updated[uid]['correct'] for uid in edited),
    }

difference = Counter(
    int(qa['dense_inline'][uid]['correct']) - int(qa['dense'][uid]['correct'])
    - int(qa['reply_phase_action_date_inline'][uid]['correct'])
    + int(qa['reply_phase_action_date'][uid]['correct'])
    for uid in sorted(a)
)
values = sorted(difference)
difference_draws = rng.multinomial(299, [difference[v] / 299 for v in values], size=50000)
interaction_ci = np.quantile(difference_draws @ values * 100 / 299, [.025, .975])

costs = {}
for condition, result in js(base + 'comparison.json')['conditions'].items():
    roles = [result['resources'][role] for role in ('agent', 'judge')]
    costs[condition] = {
        'logical_input_tokens': sum(role['logical']['input_tokens'] for role in roles),
        'logical_minutes': round(sum(role['logical']['request_seconds'] for role in roles) / 60, 2),
        'new_minutes': round(sum(role['new']['request_seconds'] for role in roles) / 60, 2),
        'peak_mlx_gib': round(max(role['logical']['peak_mlx_allocated_bytes'] for role in roles) / 2**30, 3),
    }

audit = js('reports/defense_20261120/reliability/review_summary.json')
assert [sum(audit['reviewed_cells'][key].values()) for key in
        ('annotation_only', 'raw_only', 'both_correct', 'both_wrong')] == [44, 17, 4, 4]
assert sum(sum(row.values()) for row in audit['reviewed_cells'].values()) == audit['reviewed_pairs'] == 69

from check_calendar import build as build_calendar
calendar = build_calendar(root)
assert calendar == js('submission/CALENDAR_VERIFICATION.json'), 'Calendar snapshot differs'
rerank_draws = np.random.default_rng(299211).multinomial(128, [4/128,4/128,120/128], size=50000)
rerank_ci = np.quantile((rerank_draws[:,1]-rerank_draws[:,0])*100/128, [.025,.975])
assert np.allclose(rerank_ci, [-4.6875,4.6875])
poster_data = js('submission/POSTER_DATA.json')['data']
assert poster_data[0]['official_automated_judge']['raw'] == 84
assert poster_data[0]['official_automated_judge']['annotation'] == 111
assert poster_data[1]['official_automated_judge']['raw'] == 40
assert poster_data[1]['official_automated_judge']['annotation'] == 50
sha={k:hashlib.sha256((root/base/('qa_'+k+'.jsonl')).read_bytes()).hexdigest() for k in expected}
print(json.dumps({'scope':'Saved-output recount; no model calls; not a full upstream reproduction',
    'development_n':128,'held_out_n':299,'split_overlap':0,'formal_correct':expected,
    'identical_ordered_top10_pairs':299,'paired_counts':{'both_correct':67,'gains':44,'losses':17,'both_wrong':171},
    'bootstrap_seed':299211,'bootstrap_draws':50000,'paired_95_ci_pp':ci.tolist(),
    'dev_correct':{k:rr['methods'][k]['correct'] for k in ['bm25','dense','fusion','full']},
    'annotation_exposure': exposure, 'interaction_ci_pp': interaction_ci.tolist(),
    'resource_costs': costs, 'ai_review_cells': audit['reviewed_cells'], 'qa_sha256':sha,
    'reranker_paired_95_ci_pp':rerank_ci.tolist(),
    'calendar_check':'passed: reparsed, source-checked, all and conditional subsets',
    'calendar_primary':{k:{field:v['primary'][field] for field in
        ['n','raw','annotation','gains','losses','delta_pp','paired_95_ci_pp']}
        for k,v in calendar['datasets'].items()}},indent=2))
