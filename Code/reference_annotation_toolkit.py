"""Reference-annotation toolkit for IPM-D-26-04293 (revision v2), Section 4.1 protocol.

Usage
  python reference_annotation_toolkit.py sample   comments.xlsx units.xlsx outdir   [--n 300 --pilot 30 --seed 2026]
  python reference_annotation_toolkit.py metrics  outdir   (after the coders filled the sheets)

Inputs
  comments.xlsx : comment_id, text (full response as sent to the LLM), faculty, pseudonym_course_id
  units.xlsx    : 1_oke_opinion_unit_export (comment_id, opinion_id, pseudonym_course_id, faculty,
                  text_span, aspect, polarity, score, subaspect)

Sampling: stratified random sample by faculty x comment-length tercile (proportional allocation,
at least one comment per non-empty stratum); a disjoint pilot sample for coder training.

Round 1 (segmentation_coderX.xlsx): one row per human opinion unit; coders copy a verbatim span
  from the comment and give aspect, polarity and intensity (-1..+1). LLM output is NOT shown.
Round 2 (subaspect_coderX.xlsx): LLM-extracted negative units of the sample; coders choose the
  sub-aspect from the taxonomy list (or NONE). The LLM label is NOT shown.
Adjudication: adjudicated_round1.xlsx / adjudicated_round2.xlsx in the same format.
"""
import sys, os, re, json, argparse
import numpy as np, pandas as pd
from sklearn.metrics import cohen_kappa_score, f1_score, accuracy_score

ASPECTS = ['Tartalom és módszertan', 'Oktató jelenléte és támogatás', 'Értékelési rendszer és visszacsatolás',
           'Strukturáltság és kurzusdesign', 'Érzelmi és pszichológiai biztonság', 'Interakció és bevonódás',
           'Tanulást segítő digitális környezet', 'Közösségi beágyazottság']
POLARITIES = ['positive', 'negative', 'neutral']

# ---------------------------------------------------------------- sampling
def draw_sample(comments, n=300, pilot=30, seed=2026):
    c = comments.copy()
    c['len'] = c.text.astype(str).str.len()
    c['len_tercile'] = pd.qcut(c['len'].rank(method='first'), 3, labels=['short', 'medium', 'long'])
    c['stratum'] = c.faculty.astype(str) + '|' + c.len_tercile.astype(str)
    rng = np.random.default_rng(seed)
    pil = c.groupby('stratum', group_keys=False).apply(lambda g: g.sample(min(len(g), max(1, round(pilot * len(g) / len(c)))), random_state=seed))
    pil = pil.sample(min(pilot, len(pil)), random_state=seed)
    rest = c.drop(pil.index)
    alloc = (rest.stratum.value_counts() / len(rest) * n).round().astype(int).clip(lower=1)
    while alloc.sum() > n: alloc[alloc.idxmax()] -= 1
    while alloc.sum() < n: alloc[alloc.idxmin()] += 1
    main = pd.concat([rest[rest.stratum == s].sample(min(k, (rest.stratum == s).sum()), random_state=int(rng.integers(1e9)))
                      for s, k in alloc.items()])
    return pil, main

def write_sheets(pilot, main, units, outdir, taxonomy_labels):
    os.makedirs(outdir, exist_ok=True)
    for name, df in [('pilot', pilot), ('main', main)]:
        df[['comment_id', 'faculty', 'len_tercile', 'text']].to_excel(f'{outdir}/{name}_comments.xlsx', index=False)
        r1 = df[['comment_id', 'text']].copy()
        r1 = r1.loc[r1.index.repeat(6)].reset_index(drop=True)   # up to six unit rows per comment; add rows if needed
        r1['unit_no'] = r1.groupby('comment_id').cumcount() + 1
        r1['text'] = np.where(r1.unit_no == 1, r1.text, '')
        for col in ['span_verbatim', 'aspect', 'polarity', 'intensity_-1_to_1', 'note']: r1[col] = ''
        for coder in ['coder1', 'coder2']:
            r1.to_excel(f'{outdir}/{name}_round1_segmentation_{coder}.xlsx', index=False)
        neg = units[(units.comment_id.isin(df.comment_id)) & (units.polarity == 'negative')]
        r2 = neg[['opinion_id', 'comment_id', 'aspect', 'text_span']].copy(); r2['subaspect_human'] = ''; r2['note'] = ''
        r2 = r2.sample(frac=1, random_state=7)   # shuffle; LLM sub-aspect hidden
        for coder in ['coder1', 'coder2']:
            r2.to_excel(f'{outdir}/{name}_round2_subaspect_{coder}.xlsx', index=False)
    pd.DataFrame([(a, s) for a, ls in taxonomy_labels.items() for s in ls + ['NONE']], columns=['aspect', 'subaspect']).to_excel(f'{outdir}/taxonomy_list.xlsx', index=False)
    meta = {'n_main': len(main), 'n_pilot': len(pilot), 'strata': main.stratum.value_counts().to_dict()}
    json.dump(meta, open(f'{outdir}/sample_meta.json', 'w'), indent=1, ensure_ascii=False)
    return meta

# ---------------------------------------------------------------- matching and metrics
def toks(s): return set(re.findall(r'\w+', str(s).lower()))
def jacc(a, b):
    A, B = toks(a), toks(b); return len(A & B) / len(A | B) if A | B else 0.0

def match_units(llm, hum, thr=0.5):
    """Greedy one-to-one matching of LLM and human spans within each comment by token Jaccard."""
    pairs = []
    for cid, h in hum.groupby('comment_id'):
        l = llm[llm.comment_id == cid]
        cand = sorted(((jacc(a.text_span, b.span_verbatim), i, j) for i, a in l.iterrows() for j, b in h.iterrows()), reverse=True)
        used_i, used_j = set(), set()
        for s, i, j in cand:
            if s < thr: break
            if i in used_i or j in used_j: continue
            used_i.add(i); used_j.add(j); pairs.append((i, j, s))
    return pd.DataFrame(pairs, columns=['llm_idx', 'hum_idx', 'jaccard'])

def seg_prf(llm, hum, thr=0.5):
    m = match_units(llm, hum, thr); p = len(m) / max(len(llm), 1); r = len(m) / max(len(hum), 1)
    return dict(precision=p, recall=r, f1=2 * p * r / (p + r) if p + r else 0.0, n_llm=len(llm), n_ref=len(hum), n_matched=len(m)), m

def cls_metrics(y_ref, y_hat):
    return dict(accuracy=accuracy_score(y_ref, y_hat), macro_f1=f1_score(y_ref, y_hat, average='macro'),
                kappa=cohen_kappa_score(y_ref, y_hat), n=len(y_ref))

def krippendorff_nominal(a, b):
    """Krippendorff's alpha, nominal, two coders, no missing values."""
    vals = pd.Series(list(a) + list(b)); cats = vals.unique()
    o = pd.crosstab(pd.Series(list(a) + list(b), name='x'), pd.Series(list(b) + list(a), name='y')).reindex(index=cats, columns=cats, fill_value=0).values.astype(float)
    n = o.sum(); nc = o.sum(1); Do = (n - np.trace(o)); De = (n * n - (nc ** 2).sum()) / (n - 1)
    return 1 - Do / De if De else np.nan

def cluster_bootstrap(df, fn, key='comment_id', B=2000, seed=1):
    ids = df[key].unique(); rng = np.random.default_rng(seed); vals = []
    grp = {k: g for k, g in df.groupby(key)}
    for _ in range(B):
        s = rng.choice(ids, len(ids), replace=True); vals.append(fn(pd.concat([grp[k] for k in s])))
    return np.percentile(vals, [2.5, 97.5])

def affected_course_pr(units_llm, units_ref, level='aspect'):
    """Course-level detection: set of (course, category) with at least one negative unit."""
    L = set(map(tuple, units_llm[units_llm.polarity == 'negative'][['pseudonym_course_id', level]].values))
    R = set(map(tuple, units_ref[units_ref.polarity == 'negative'][['pseudonym_course_id', level]].values))
    tp = len(L & R); return dict(precision=tp / max(len(L), 1), recall=tp / max(len(R), 1), n_llm=len(L), n_ref=len(R))

def run_metrics(outdir, units):
    res = {}
    r1 = {c: pd.read_excel(f'{outdir}/main_round1_segmentation_{c}.xlsx').dropna(subset=['span_verbatim']) for c in ['coder1', 'coder2']}
    adj1 = pd.read_excel(f'{outdir}/adjudicated_round1.xlsx').dropna(subset=['span_verbatim'])
    llm = units[units.comment_id.isin(adj1.comment_id.unique())].copy()
    # segmentation
    res['seg_llm_vs_ref'], m = seg_prf(llm, adj1)
    res['seg_coder1_vs_coder2'], m12 = seg_prf(r1['coder1'].rename(columns={'span_verbatim': 'text_span'}), r1['coder2'])
    res['seg_exact_match_share'] = float((llm.loc[m.llm_idx, 'text_span'].str.strip().values == adj1.loc[m.hum_idx, 'span_verbatim'].str.strip().values).mean()) if len(m) else np.nan
    # aspect / polarity / sentiment on matched units
    L, R = llm.loc[m.llm_idx].reset_index(drop=True), adj1.loc[m.hum_idx].reset_index(drop=True)
    res['aspect'] = cls_metrics(R.aspect, L.aspect); res['polarity'] = cls_metrics(R.polarity, L.polarity)
    res['sentiment_spearman'] = float(pd.Series(L.score.values).corr(pd.Series(pd.to_numeric(R['intensity_-1_to_1']).values), method='spearman'))
    # inter-coder on matched coder units
    A, Bc = r1['coder1'].loc[m12.llm_idx].reset_index(drop=True), r1['coder2'].loc[m12.hum_idx].reset_index(drop=True)
    res['alpha_aspect'] = krippendorff_nominal(A.aspect, Bc.aspect); res['alpha_polarity'] = krippendorff_nominal(A.polarity, Bc.polarity)
    # round 2: sub-aspect
    r2 = {c: pd.read_excel(f'{outdir}/main_round2_subaspect_{c}.xlsx') for c in ['coder1', 'coder2']}
    adj2 = pd.read_excel(f'{outdir}/adjudicated_round2.xlsx').merge(units[['opinion_id', 'subaspect']], on='opinion_id')
    res['subaspect'] = cls_metrics(adj2.subaspect_human.astype(str), adj2.subaspect.astype(str))
    res['subaspect_by_aspect'] = {a: cls_metrics(g.subaspect_human.astype(str), g.subaspect.astype(str)) for a, g in adj2.groupby('aspect')}
    j = r2['coder1'].merge(r2['coder2'], on='opinion_id', suffixes=('_1', '_2'))
    res['alpha_subaspect'] = krippendorff_nominal(j.subaspect_human_1.astype(str), j.subaspect_human_2.astype(str))
    # affected-course detection (aspect level, from round-1 units)
    ref_units = adj1.merge(units[['comment_id', 'pseudonym_course_id']].drop_duplicates(), on='comment_id')
    res['affected_courses_aspect'] = affected_course_pr(llm, ref_units)
    # cluster-bootstrap CIs for the main accuracies
    MM = pd.DataFrame({'comment_id': R.comment_id, 'a_ok': (R.aspect.values == L.aspect.values), 'p_ok': (R.polarity.values == L.polarity.values)})
    res['aspect_accuracy_CI'] = cluster_bootstrap(MM, lambda d: d.a_ok.mean()).tolist()
    res['polarity_accuracy_CI'] = cluster_bootstrap(MM, lambda d: d.p_ok.mean()).tolist()
    json.dump(res, open(f'{outdir}/reference_metrics.json', 'w'), indent=1, default=float, ensure_ascii=False)
    return res

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('mode'); ap.add_argument('args', nargs='*')
    ap.add_argument('--n', type=int, default=300); ap.add_argument('--pilot', type=int, default=30); ap.add_argument('--seed', type=int, default=2026)
    a = ap.parse_args()
    if a.mode == 'sample':
        comments, units, outdir = pd.read_excel(a.args[0]), pd.read_excel(a.args[1]), a.args[2]
        tax = {asp: sorted(units[(units.aspect == asp) & ~units.subaspect.astype(str).str.startswith('OTHER')].subaspect.dropna().unique().tolist()) for asp in ASPECTS}
        pil, main = draw_sample(comments, a.n, a.pilot, a.seed)
        print(write_sheets(pil, main, units, outdir, tax))
    elif a.mode == 'metrics':
        outdir = a.args[0]; units = pd.read_excel(a.args[1]) if len(a.args) > 1 else None
        print(json.dumps(run_metrics(outdir, units), indent=1, default=float, ensure_ascii=False))
