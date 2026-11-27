# Validation model settings and source coverage

Sources: production Rmd v2.26 (Section 1.1), supplementary `S5_code/llmx.py`, `run_absa.py`, `variants.py`, `run_sev.py`; manuscript Sections 4.2–4.4 and Tables 7–8, 11. See [production settings](S1_prompts_schemas_config.md) and [validation prompts](validation_and_baseline_prompts.md).

## Extraction runs on the reference sample

| Run ID in Python | Model ID sent to gateway | Reasoning effort | Replicate argument | Prompt |
| --- | --- | --- | --- | --- |
| sol_r0 | openai/gpt-5.6-sol | low | 0 | base |
| sol_r1 | openai/gpt-5.6-sol | low | 1 | base |
| sol_r2 | openai/gpt-5.6-sol | low | 2 | base |
| sol_perm | openai/gpt-5.6-sol | low | 0 | permuted |
| sol_para | openai/gpt-5.6-sol | low | 0 | reworded |
| gpt52 | openai/gpt-5.2 | low | 0 | base |
| gemini35f | google/gemini-3.5-flash | omitted | 0 | base |
| gptoss120b | openai/gpt-oss-120b | omitted | 0 | base |
| gemma4_31b | google/gemma-4-31b-it | omitted | 0 | base |

The supplied runner lists three repeated extraction runs (sol_r0–r2) in addition to the separately generated production R run. Replicate is a cache discriminator, not a model sampling seed. `run_absa.py` uses 12 workers. The gateway client requests strict JSON-schema response format, sends a system message when nonempty and a user message, sets reasoning effort only when provided, and does not set temperature. Client timeout is 600 seconds, up to five transport attempts, backoff 2 × (attempt index + 1) seconds plus random jitter. Up to three semantic validation attempts per extraction; invalid aspect, polarity or non-verbatim/empty span are reported back to the model. Cache replicate key is `replicate * 10 + attempt_index`. The Python gateway schema does not set explicit sentiment-score bounds, unlike the R production schema. The validation function does not implement the production R sentiment-sign and neutral-score checks; do not treat the two implementations as identical in all validation details.

## Severity runs

| Run | Gateway model | Reasoning effort | Quote set | Replicate argument |
| --- | --- | --- | --- | --- |
| sol_repeat | openai/gpt-5.6-sol | xhigh | original | 1, 2 |
| sol_draw1–3 | openai/gpt-5.6-sol | xhigh | resampled | 0 |
| gpt52 | openai/gpt-5.2 | high | original | 0 |
| gemini35f | google/gemini-3.5-flash | omitted | original | 0 |
| gptoss120b | openai/gpt-oss-120b | omitted | original | 0 |
| gemma4_31b | google/gemma-4-31b-it | omitted | original | 0 |

`run_sev.py` selects the strongest negative unit per course and category by absolute sentiment (ties by opinion ID), then deduplicates normalized quotation strings. For pools with more than 20 quotes, draws 1–3 sample without replacement using `random.Random(seed*100003+sum(map(ord,k)))`, where k is the category identifier. Pools of at most 20 are retained. Ten workers. Original quote sets were loaded from the production cache. No actual quotes or restricted inputs are distributed in this prompt documentation.

## Remaining limitations

The exact baseline runner settings and the independent sub-aspect classification runner/settings for Table 8 are not verified from the supplied scripts; do not infer them from the extraction runner. The summarization and summary-mapping prompts remain unavailable. These limitations are recorded rather than inventing missing experimental artifacts.
