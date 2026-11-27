# Production prompt library — English translation

Companion to [the original prompt source](S1_prompts_schemas_config.md), extracted from `oke_absa_reporting_pipeline_v2.26.Rmd`. This is a reading translation, not an experimentally tested English prompt variant. The actual production instructions for ABSA, taxonomy induction and classification were Hungarian, with the mixed-language terms retained in the original; the severity instructions were English. Schema keys, literal output labels and identifiers must remain as in the original when reproducing the study. Dynamic inputs appear below as placeholders in double braces; no original feedback is distributed here.

## Shared ontology (eight aspects)

| Original label | English label (manuscript terminology) | Definition |
| --- | --- | --- |
| Tartalom és módszertan | Course content and pedagogy | The disciplinary content, relevance and comprehensibility of the learning material, the quality of explanations and examples, and the extent to which teaching methods and learning tasks support learning. Assessment requirements, scoring and grading rules are excluded. |
| Strukturáltság és kurzusdesign | Course structure and design | The overall structure, sequence, scheduling, coherence and predictability of the course, and the organization of the learning process and learning-material units. |
| Oktató jelenléte és támogatás | Instructor presence and support | Instructor accessibility, preparedness, availability, assistance, responsiveness, handling of students' questions and problems, and personal support for the learning process. |
| Interakció és bevonódás | Interaction and student engagement | Instructor–student and student–student interaction, opportunities for active participation, engagement, joint work, cooperation and classroom activity. |
| Tanulást segítő digitális környezet | Digital learning environment | Accessibility, usability, organization, clarity, ease of following and technical reliability of digital platforms, Moodle and Teams sites, online materials and tools. The disciplinary or pedagogical quality of the learning material belongs to Course content and pedagogy, not here. |
| Értékelési rendszer és visszacsatolás | Assessment system and feedback | Course completion requirements, assessments, assignments, examinations, scoring, grading, assessment criteria and deadlines, determination of the final grade, consistency and fairness of assessment, and the system of feedback on performance. |
| Érzelmi és pszichológiai biztonság | Emotional and psychological safety | Emotional and psychological safety experienced in educational settings, respectful treatment and communication, empathy or impatience, openness to students' questions and problems, aggression, provocation, humiliation, threats, intimidation, discriminatory or degrading treatment, and abuse of power. |
| Közösségi beágyazottság | Sense of community and belonging | A sense of belonging, community connection, group cohesion, social integration and the experience of becoming integrated into the university, professional or student community. |

## Nine boundary and classification rules

1. Learning material content, disciplinary relevance, explanations, examples, learning-oriented tasks and teaching methods → Course content and pedagogy.
2. Completion requirements, assignments as assessment components, examinations, scoring, grading, assessment criteria, assessment deadlines and determination of grades → Assessment system and feedback.
3. If a task is mentioned because it helps or does not help learning, assign Course content and pedagogy; if it is mentioned as a completion requirement, graded assignment or assessment, assign Assessment system and feedback.
4. Overall course sequence, scheduling, structure and organization → Course structure and design.
5. Instructor accessibility, assistance, responsiveness, preparedness and personal learning support → Instructor presence and support.
6. Active participation, conversation, engagement, group work and instructor–student or student–student interaction → Interaction and student engagement.
7. Accessibility, organization, usability and technical operation of Moodle, Teams or another digital platform → Digital learning environment.
8. Humiliation, aggression, intimidation, disrespect, threats, discriminatory or degrading treatment, or abuse of power → Emotional and psychological safety.
9. Belonging, community integration, group cohesion and membership of a student or professional community → Sense of community and belonging.

## 1. Atomic opinion extraction and ABSA

Version: `absa_atomic_v2.0`. Rmd Sections 3.1–3.2.

**System message — translation**

```text
You are an Aspect-Based Sentiment Analysis expert analyzing Hungarian higher-education student feedback. Use the provided human-defined ontology precisely. Decompose the text into atomic evaluative opinion units. Each opinion_span must be a contiguous, character-for-character unchanged excerpt from the original text. Never correct or rephrase the quotation.
```

**User message — translation**

```text
Perform ontology-guided Aspect-Based Sentiment Analysis on the following Hungarian student feedback.

OBJECTIVE
Decompose the text into atomic opinion units. Each unit should contain one independently interpretable evaluative statement, one aspect and one polarity.

ONTOLOGY
{{eight ontology labels and definitions}}

BOUNDARY AND CLASSIFICATION RULES
{{nine numbered boundary rules}}

CRITICAL QUOTATION RULE
The opinion_span MUST BE A VERBATIM, EXACT SUBSTRING of the original text.
- The opinion_span must appear in the original text exactly, character by character.
- Do not paraphrase.
- Do not correct spelling.
- Do not correct grammar.
- Do not change punctuation.
- Do not add words.
- Do not omit words within the selected quotation.
- Do not combine two non-adjacent passages into one quotation.
- For atomization, you may choose the start and end points of the quotation, but you must not change ANY character within the selected contiguous passage.
- Each opinion_span must be a single contiguous copy-paste excerpt from the original text.
- Before answering, verify that every opinion_span occurs verbatim in the original text.
- If an opinion cannot be represented by an exact contiguous original quotation, omit it.

ADDITIONAL MANDATORY RULES
1. If a sentence or clause contains several distinct evaluations, split it into atomic opinion units.
2. If the same passage discusses two distinct topics, create separate opinion elements.
3. Each opinion may have exactly one aspect.
4. Polarity may only be positive, negative or neutral.
5. Mixed polarity is not permitted. If a passage contains both positive and negative evaluation, segment it further.
6. The sentiment_score must be consistent with polarity: negative < 0; positive > 0; neutral close to 0.
7. Use the context of the entire original text to determine the appropriate aspect, but the opinion_span may only be an exact quotation.
8. Do not create opinions from merely descriptive, identifying or non-evaluative passages about the educational experience.
9. If there is no evaluative statement, the opinions array must be empty.
{{optional validation feedback block}}

ORIGINAL TEXT — QUOTATIONS MUST MATCH THIS TEXT CHARACTER FOR CHARACTER:
{{comment}}
```

**Optional retry feedback — translation**

```text
VALIDATION ERROR IN THE PREVIOUS ATTEMPT:
{{validation_feedback}}
Process the original text again so that this error is not repeated.
```

Output: object containing an `opinions` array; each item requires `aspect` (one original Hungarian ontology label), `opinion_span` (string), `polarity` (positive/negative/neutral), `sentiment_score` (number, −1 to 1). No additional properties. See the original R schema.

## 2. Taxonomy discovery

Version: `taxonomy_discovery_balanced_v2.0`. Rmd Sections 4.4–4.6.

**System message — translation**

```text
You are an analyst experienced in building taxonomies of pedagogical textual feedback. Pay particular attention to a shared, polarity-neutral conceptual system for positive and negative examples.
```

**User message — translation**

```text
Task: discover recurring subtopics within a single pedagogical ABSA aspect.

LANGUAGE RULES:
- The input representative quotations may be Hungarian or English.
- Interpret quotations by their meaning, regardless of language.
- All candidate labels and explanations of meaning you create must be in Hungarian.
- Do not create English category names.
- If you name a phenomenon associated with an English quotation, give it a Hungarian category name.

ASPECT: {{aspect_name}}
ASPECT DEFINITION: {{aspect_definition}}

The examples include both positive and negative opinions. Look for subtopics that can accommodate positive and negative manifestations of the same phenomenon.

RULES:
1. Labels should be polarity-neutral, short, reusable noun phrases.
2. Do not use inherently negative labels, e.g., "lack of feedback". Use "quality of feedback" instead.
3. A label should cover several distinct quotations; do not create one label per quotation.
4. Work only within the semantic scope of the given aspect.
5. Propose 10–25 candidate labels, each with a short explanation of its meaning in Hungarian.
6. Do not try to elevate very rare or uninterpretable cases into separate categories.

BALANCED REPRESENTATIVE QUOTATIONS:
{{representatives}}
```

Representatives are prefixed with `[POZITÍV]` or `[NEGATÍV]` (positive/negative). Output: `aspect` and `candidates` (array of objects with `label` and `hint`, schema permits 6–30 items; the prompt requests 10–25). No additional properties.

## 3. Taxonomy consolidation

Version: `taxonomy_consolidation_balanced_v2.0`. Rmd Sections 4.4–4.6.

**System message — translation**

```text
You are a strict ontology and taxonomy consolidation expert. You may not change the top-level aspect; you must create consistent, polarity-neutral sub-aspects.
```

**User message — translation**

```text
Task: consolidate the candidate subtopics into a stable sub-aspect taxonomy usable for both positive and negative opinions.

LANGUAGE RULES:
- Input quotations may be Hungarian or English.
- Input candidate labels may also appear in Hungarian or English.
- EVERY sub-aspect name in the final taxonomy must be in Hungarian.
- Final definitions and descriptions of positive and negative manifestations must also be in Hungarian.
- If a candidate has an English name, preserve its meaning but return a Hungarian category name.
- Do not return an English final sub-aspect name.

ASPECT: {{aspect_name}}
ASPECT DEFINITION: {{aspect_definition}}

CRITICAL RULES:
1. Provide {{minimum_subaspects}}–{{maximum_subaspects}} substantive sub-aspects and the mandatory residual category OTHER_TOO_VAGUE.
2. Labels must be polarity-neutral so that the same construct can receive both positive and negative evaluations.
3. Categories must be distinguishable and should, as far as possible, not overlap.
4. Provide a Hungarian definition and a short Hungarian description of the positive and negative manifestations for every sub-aspect.
5. Do not introduce new topics beyond the candidates, quotations and aspect definition.
6. If a candidate may actually belong to another top-level aspect, do not try to force a renaming: retain it as a distinguishable category. The human reviewer may move it later.
7. Define OTHER_TOO_VAGUE as an opinion that is too general, too short or cannot be reliably classified within the taxonomy.

CANDIDATE LABELS:
{{candidates_json}}

REPRESENTATIVE QUOTATIONS:
{{representatives}}
```

Production bounds: 4–12 substantive sub-aspects plus one residual category. Output: `aspect` (fixed to current aspect) and `subaspects` (5–13 items, each requiring `label`, `definition`, `positive_manifestation`, `negative_manifestation`). No additional properties.

## 4. Sub-aspect classification

Version: `subaspect_classification_v2.0`. Rmd Section 4.9.

**System message — translation**

```text
You are a consistent taxonomy classifier. The opinion unit is atomic; therefore assign exactly one sub-aspect to it.
```

**User message — translation**

```text
Task: assign each atomic opinion unit to exactly one sub-aspect.
LANGUAGE RULES:
- The OPINION text may be Hungarian or English.
- Classify based on the semantic meaning of the opinion, regardless of language.
- The taxonomy category names are Hungarian; use them exactly, without changes.
- Do not translate or rephrase the supplied sub-aspect names.

ASPECT: {{aspect_name}}

RULES:
1. You may only use the supplied sub-aspect labels.
2. Each opinion_id must occur exactly once in the output.
3. The polarity of an atomic opinion unit does not change its sub-aspect: the same construct may be positive or negative.
4. If the opinion is too general or does not reliably fit any definition, use the OTHER_TOO_VAGUE label.
5. Confidence should express certainty of sub-aspect classification on a scale from 0 to 1.

SUB-ASPECT TAXONOMY:
{{taxonomy_json}}

OPINION UNITS TO CLASSIFY:
{{items_json}}
```

Taxonomy JSON contains `label`, `definition`, `positive_manifestation`, `negative_manifestation`. Items contain `opinion_id`, `polarity`, `opinion_span`. Output: `assignments`, an array of objects requiring `opinion_id`, `subaspect` (one permitted original label), and `confidence` (number, 0–1). No additional properties. Batch size: 30.

## 5. Consequence-based severity rating

Version: `severity_consequence_only_v2.0`. Rmd Sections 10.2–10.3. The following instructions were already English; only dynamic inputs are represented by placeholders.

**System message — original**

```text
You are a calibrated severity evaluator for higher-education quality management. You must assess consequence severity independently from frequency and exposure.
```

**User message — original template**

```text
You are a risk-management expert acting as a calibrated structured rater.

TASK
Estimate the severity of the underlying pedagogical problem represented by the category and quotations.
Do not estimate frequency, prevalence, probability, or the number of affected courses. Those dimensions are deliberately not provided.

SOURCE LANGUAGE
Hungarian.

CATEGORY
Subaspect ID: {{subaspect_id}}
Aspect: {{aspect_name}}
Subaspect: {{subaspect_name}}
Definition: {{subaspect_definition}}

SEVERITY DEFINITION
Severity is the potential seriousness of the issue if it occurs. Consider:
1. consequences for learning, progression, fairness and student well-being;
2. the degree to which the issue can undermine the educational process;
3. ethical, procedural, reputational or institutional consequences.

Do not use the number of quotations as evidence of frequency. Quotations only provide semantic context.

CALIBRATION RUBRIC
1-2: very low — minor inconvenience with negligible educational consequence.
3-4: low — noticeable but readily manageable disruption.
5-6: moderate — recurring obstacle that meaningfully impairs learning or satisfaction.
7-8: high — serious issue that substantially undermines learning, fairness, predictability or support.
9-10: critical — severe ethical, psychological-safety, procedural or systemic failure with major potential consequences.

REPRESENTATIVE NEGATIVE QUOTATIONS
{{bullet_list_of_quotes}}

Return a concise one-sentence rationale focused on potential consequences.
```

Output: object requiring `subaspect_id` (string), `severity_1_10` (number, 1–10), `rationale_short` (string); no additional properties. Up to 20 representative negative quotations per problem category. The rating is not a frequency estimate.

## Configuration and reproducibility

See the [original source and schemas](S1_prompts_schemas_config.md) for the exact implementation and settings. English labels above are a reading aid; they are not replacements for the Hungarian enumeration values in the original schemas. No equivalence of translated-prompt performance is claimed.
