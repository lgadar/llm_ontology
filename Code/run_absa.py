import sys, json, pandas as pd
sys.path.insert(0, "exp")
from llmx import *; from variants import *
samp = pd.read_excel("n/hitl_method_validation_2024_25_2_article_aligned.xlsx", "reference_sample")
texts = list(zip(samp.text_id, samp.original_text.astype(str)))
RUNS = [("sol_r0", "openai/gpt-5.6-sol", "low", 0, absa_prompt), ("sol_r1", "openai/gpt-5.6-sol", "low", 1, absa_prompt),
        ("sol_r2", "openai/gpt-5.6-sol", "low", 2, absa_prompt), ("sol_perm", "openai/gpt-5.6-sol", "low", 0, prompt_perm),
        ("sol_para", "openai/gpt-5.6-sol", "low", 0, prompt_para), ("gpt52", "openai/gpt-5.2", "low", 0, absa_prompt),
        ("gemini35f", "google/gemini-3.5-flash", None, 0, absa_prompt), ("gptoss120b", "openai/gpt-oss-120b", None, 0, absa_prompt),
        ("gemma4_31b", "google/gemma-4-31b-it", None, 0, absa_prompt)]
sel = sys.argv[1:] or [r[0] for r in RUNS]
for name, model, eff, rep, pf in [r for r in RUNS if r[0] in sel]:
    cp = f"exp/cache/absa_{name}.jsonl"; cache = load_cache(cp)
    res = pmap(lambda t: (t[0], run_absa(model, t[1], eff, rep, cp, cache, prompt_fn=pf)), texts, workers=12)
    json.dump({tid: r for tid, r in res}, open(f"exp/res_absa_{name}.json", "w"), ensure_ascii=False)
    ok = sum(r["ok"] for _, r in res); print(name, "ok", ok, "/", len(res), "units", sum(len(r.get("opinions", [])) for _, r in res if r["ok"]), flush=True)
