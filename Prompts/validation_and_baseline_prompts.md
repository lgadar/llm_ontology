# Validation and baseline prompts — original wording and English reading translation

Sources: supplementary `S5_code/llmx.py`, `variants.py`, `run_absa.py`, `run_sev.py`. The base ABSA prompt and ontology match the production source (see [original](S1_prompts_schemas_config.md) and [English translation](production_prompts_en.md)). The experiments use the Python gateway implementation; its schemas differ from the R production schemas in some numeric bounds. The templates below use explicit placeholders rather than feedback records. English translations were not used as experimental prompts.

## 1. Permuted prompt (P1)

Original implementation:
```python
_r = random.Random(11)
ONTO_P = ONTOLOGY[:]; _r.shuffle(ONTO_P)
RULES_P = RULES[:]; _r.shuffle(RULES_P)
def prompt_perm(text, fb=None): return absa_prompt(text, fb, ONTO_P, RULES_P)
```
The base system/user wording is unchanged; the ontology and boundary rules are independently shuffled in sequence with the same seeded random generator. See the production library for definitions and rules.

## 2. Reworded prompt (P2)

Original template (rendered from `prompt_para`):
```text
Az alábbi magyar nyelvű hallgatói értékelést kell aspektusalapú véleményelemzéssel feldolgoznod.

Bontsd a szöveget a lehető legkisebb önálló értékelő állításokra. Minden állításhoz pontosan egy kategóriát és egy polaritást rendelj.

Kategóriák (csak ezeket használhatod):
{{ontology formatted as "* {aspect} — {definition}"}}

Besorolási segédlet:
{{rules formatted as "- {rule}"}}

Idézési előírás: minden opinion_span az eredeti szöveg egyetlen összefüggő, betűre pontos részlete legyen. Ne javíts helyesírást vagy írásjelet, ne hagyj ki és ne adj hozzá szót, ne fűzz össze távoli szövegrészeket. Ha valamit nem lehet pontos idézettel visszaadni, hagyd el.

További előírások: a vegyes polaritású részt tovább kell bontani; a polarity positive, negative vagy neutral; a sentiment_score negatív véleménynél 0-nál kisebb, pozitívnál nagyobb, semlegesnél 0 körüli; a kategória megállapításához a teljes szöveget vedd figyelembe; nem értékelő, csak leíró részletből ne készíts véleményt; értékelő állítás hiányában üres listát adj vissza.{{optional feedback}}

A FELDOLGOZANDÓ SZÖVEG:
{{text}}
```
Optional feedback: `Az előző válaszod hibás volt: {{fb}}\nJavítsd ki úgy, hogy minden idézet pontosan egyezzen az eredeti szöveggel.`

English translation:
```text
Process the following Hungarian student evaluation using aspect-based opinion analysis.

Split the text into the smallest possible independent evaluative statements. Assign exactly one category and one polarity to each statement.

Categories (use only these):
{{ontology}}

Classification guide:
{{rules}}

Quotation requirement: every opinion_span must be a single contiguous, letter-for-letter exact excerpt from the original text. Do not correct spelling or punctuation, omit or add words, or join distant passages. If something cannot be represented by an exact quotation, omit it.

Additional requirements: split mixed-polarity passages further; polarity is positive, negative or neutral; sentiment_score is less than zero for negative opinions, greater than zero for positive opinions, and around zero for neutral opinions; consider the entire text when determining the category; do not create an opinion from a non-evaluative, merely descriptive excerpt; return an empty list if there is no evaluative statement.{{optional feedback}}

TEXT TO PROCESS:
{{text}}
```
Optional feedback translation: Your previous answer was incorrect: {{fb}}. Correct it so that every quotation matches the original text exactly.

The standard ABSA system message and schema are shared with P1 and P2 in `run_absa.py`. The gateway schema uses the original Hungarian aspect enumeration, the three polarity values and a numeric sentiment_score without explicit min/max bounds.

## 3. Flat LLM baseline (whole-comment labels)

Original (`flat_prompt`):
```text
Olvasd el az alábbi magyar hallgatói visszajelzést egészként, és add meg, mely ontológiai aspektusokat értékeli, milyen polaritással.
Ne bontsd a szöveget részekre és ne idézz; minden aspektus–polaritás párt legfeljebb egyszer adj meg. Ha a szöveg egy aspektusról pozitív és negatív értékelést is tartalmaz, mindkét párt add meg. Értékelés hiányában üres listát adj.

ONTOLÓGIA
{{ontology}}

HATÁR- ÉS BESOROLÁSI SZABÁLYOK
{{rules}}

SZÖVEG:
{{text}}
```
English translation:
```text
Read the following Hungarian student feedback as a whole and specify which ontology aspects it evaluates and with what polarity.
Do not split the text into parts or quote it; provide each aspect–polarity pair at most once. If the text contains both positive and negative evaluations of an aspect, provide both pairs. Return an empty list if there is no evaluation.

ONTOLOGY
{{ontology}}

BOUNDARY AND CLASSIFICATION RULES
{{rules}}

TEXT:
{{text}}
```
Schema: object with required `labels` array; each object requires `aspect` (original ontology enumeration) and `polarity` (positive, negative, neutral). Additional properties disallowed at both levels.

## 4. Free-topic extraction ablation

Original implementation (`open_prompt`):
```python
def open_prompt(text, fb=None):
    p = absa_prompt(text, fb)
    a = p.index("ONTOLÓGIA\n"); b = p.index("KRITIKUS IDÉZÉSI SZABÁLY")
    p = p[:a] + "TÉMACÍMKE\nMinden gondolategységhez adj egy rövid (1–4 szavas) saját témacímkét (topic), amely megnevezi, mit értékel a hallgató.\n\n" + p[b:]
    return p.replace("3. Egy opinion pontosan egy aspectet kaphat.", "3. Egy opinion pontosan egy témacímkét kaphat.").replace(
        "a megfelelő aspect megállapításához", "a megfelelő témacímke megállapításához").replace(
        "egy aspectet és egy polaritást tartalmazzon", "egy témát és egy polaritást tartalmazzon")
```
English translation of the modifications: remove the ontology and boundary-rule blocks from the base ABSA user message and replace them with:

```text
TOPIC LABEL
For each opinion unit, provide a short (1–4 word) topic label of your own (topic) that names what the student is evaluating.
```
Replace the requirement for one aspect with one topic, including rule 3 ("Each opinion may have exactly one topic label") and the context instruction ("to determine the appropriate topic label"). All other base user-message instructions are retained by the function, including the original introductory wording.

Schema: `opinions` array; each object requires `topic` (string), `opinion_span` (string), `polarity` (positive/negative/neutral), `sentiment_score` (number). Additional properties disallowed. The separate baseline runner, including its system-message choice, has not been recovered; the above is the documented user-prompt generator, not a claim that the complete invocation has been verified.

## 5. Post-hoc ontology mapping

Original (`map_prompt`):
```text
Rendeld az alábbi, szabad témacímkével ellátott hallgatói véleményrészleteket a megadott ontológia pontosan egy aspektusához.

ONTOLÓGIA
{{ontology}}

RÉSZLETEK (sorszám. [témacímke] idézet):
{{items formatted as "{i}. [{topic}] {span}", zero-based enumeration}}
```
English translation:
```text
Assign each of the following student opinion excerpts with free topic labels to exactly one aspect of the supplied ontology.

ONTOLOGY
{{ontology}}

EXCERPTS (index. [topic label] quotation):
{{items}}
```
Schema: `mapped` array; each object requires `i` (integer) and `aspect` (one original ontology label). Additional properties disallowed. System-message choice is not verified.

## 6. Severity validation

The system message and user message in `run_sev.py` reproduce the English production severity instructions (see [Section 5](production_prompts_en.md#5-consequence-based-severity-rating)). The gateway schema requires `subaspect_id` (string), `severity_1_10` (number, no explicit bounds in this Python schema), and `rationale_short` (string), with no additional properties. No additional prompt is required for repeated calls, alternative models, or resampled quotation sets.

## 7. Outstanding source verification

The manuscript describes a summarization baseline and a separate mapping of summary items to problem categories (Sections 4.3 and 5.4). Their original prompts and runner are not contained in the supplied Rmd or the inspected supplementary scripts. They are not reconstructed here. The independent multi-model sub-aspect classification runner for Table 8 is also not recovered; the production classification template is documented, but the exact experimental invocation remains unverified.
