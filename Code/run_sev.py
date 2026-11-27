import sys, json, ast, re, unicodedata, random, pandas as pd, numpy as np
sys.path.insert(0, "exp"); from llmx import *
def slug(s):
    s=str(s).replace('–','_').replace('—','_'); s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+','_',s).strip('_')
SCHEMA={"type":"object","properties":{"subaspect_id":{"type":"string"},"severity_1_10":{"type":"number"},"rationale_short":{"type":"string"}},
        "required":["subaspect_id","severity_1_10","rationale_short"],"additionalProperties":False}
SYSTEM=("You are a calibrated severity evaluator for higher-education quality management. "
        "You must assess consequence severity independently from frequency and exposure.")
def prompt(sid, asp, sub, dfn, quotes):
    qb="\n".join("- "+q for q in quotes)
    return ("You are a risk-management expert acting as a calibrated structured rater.\n\nTASK\n"
      "Estimate the severity of the underlying pedagogical problem represented by the category and quotations.\n"
      "Do not estimate frequency, prevalence, probability, or the number of affected courses. Those dimensions are deliberately not provided.\n\n"
      "SOURCE LANGUAGE\nHungarian.\n\nCATEGORY\n"+f"Subaspect ID: {sid}\nAspect: {asp}\nSubaspect: {sub}\nDefinition: {dfn}\n\n"
      "SEVERITY DEFINITION\nSeverity is the potential seriousness of the issue if it occurs. Consider:\n"
      "1. consequences for learning, progression, fairness and student well-being;\n2. the degree to which the issue can undermine the educational process;\n"
      "3. ethical, procedural, reputational or institutional consequences.\n\n"
      "Do not use the number of quotations as evidence of frequency. Quotations only provide semantic context.\n\nCALIBRATION RUBRIC\n"
      "1-2: very low — minor inconvenience with negligible educational consequence.\n3-4: low — noticeable but readily manageable disruption.\n"
      "5-6: moderate — recurring obstacle that meaningfully impairs learning or satisfaction.\n"
      "7-8: high — serious issue that substantially undermines learning, fairness, predictability or support.\n"
      "9-10: critical — severe ethical, psychological-safety, procedural or systemic failure with major potential consequences.\n\n"
      "REPRESENTATIVE NEGATIVE QUOTATIONS\n"+qb+"\n\nReturn a concise one-sentence rationale focused on potential consequences.")
sev=[json.loads(l) for l in open("d/OKE_ontology_cikk/Ontologia/cache/severity_global_2024_25_2_v2_1_b001dc4a6054_gpt_5_6_sol_severity_consequence_only_v2_0.jsonl")]
orig={s['subaspect_id']:(ast.literal_eval(s['representative_quotes']) if isinstance(s['representative_quotes'],str) else s['representative_quotes']) for s in sev if s['error'] in (False,'False')}
tax=pd.read_excel("n/hitl_adjudication_disagreements_reviewed.xlsx","taxonomy_reference"); tax['sid']=tax.aspect_draft.map(slug)+"__"+tax.subaspect_draft.map(slug)
meta={r.sid:(r.aspect_draft,r.subaspect_draft,r.subaspect_definition_draft) for r in tax.itertuples()}
ou=pd.read_excel("d/OKE_ontology_cikk/1_oke_opinion_unit_export_2024_25_2.xlsx")
neg=ou[(ou.polarity=="negative")&~ou.subaspect.astype(str).str.startswith("OTHER")].copy(); neg['sid']=neg.aspect.map(slug)+"__"+neg.subaspect.map(slug)
neg['a']=neg.score.abs(); cand=neg.sort_values(['sid','pseudonym_course_id','a','opinion_id'],ascending=[True,True,False,True]).groupby(['sid','pseudonym_course_id']).head(1)
pools={k:list(dict.fromkeys(g.text_span.astype(str).str.split().str.join(' '))) for k,g in cand.groupby('sid')}
def draw(k,seed):
    p=pools[k]
    return p if len(p)<=20 else random.Random(seed*100003+sum(map(ord,k))).sample(p,20)
jobs=[]
for k in orig:
    a,s,dfn=meta[k]
    for rep in (1,2): jobs.append(("sol_repeat",rep,"openai/gpt-5.6-sol","xhigh",k,a,s,dfn,orig[k]))
    for d in (1,2,3): jobs.append((f"sol_draw{d}",0,"openai/gpt-5.6-sol","xhigh",k,a,s,dfn,draw(k,d)))
    for nm,m,e in [("gpt52","openai/gpt-5.2","high"),("gemini35f","google/gemini-3.5-flash",None),("gptoss120b","openai/gpt-oss-120b",None),("gemma4_31b","google/gemma-4-31b-it",None)]:
        jobs.append((nm,0,m,e,k,a,s,dfn,orig[k]))
cp="exp/cache/severity.jsonl"; cache=load_cache(cp)
def go(j):
    nm,rep,m,e,k,a,s,dfn,q=j
    r=call(m,SYSTEM,prompt(k,a,s,dfn,q),SCHEMA,"oke_subaspect_severity",e,rep,cp,cache)
    return {"run":nm,"rep":rep,"sid":k,"ok":r["ok"],"sev":(r["obj"].get("severity_1_10") if r["ok"] else None),"rat":(r["obj"].get("rationale_short") if r["ok"] else None),"n_quotes":len(q),"usage":r.get("usage"),"latency":r.get("latency")}
res=pmap(go,jobs,workers=10)
pd.DataFrame(res).to_json("exp/res_severity.json",orient="records",force_ascii=False)
print(pd.DataFrame(res).groupby("run").ok.agg(['sum','size']))
