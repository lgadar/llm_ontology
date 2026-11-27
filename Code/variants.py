from llmx import *
import random
# P1: permuted order of ontology aspects and disambiguation rules (content unchanged)
_r = random.Random(11)
ONTO_P = ONTOLOGY[:]; _r.shuffle(ONTO_P)
RULES_P = RULES[:]; _r.shuffle(RULES_P)
def prompt_perm(text, fb=None): return absa_prompt(text, fb, ONTO_P, RULES_P)

# P2: reworded instructions (same constraints, different wording and order)
def prompt_para(text, fb=None):
    onto = "\n".join(f"* {a} — {d}" for a, d in ONTOLOGY)
    dis = "\n".join(f"- {r}" for r in RULES)
    fbk = (f"\n\nAz előző válaszod hibás volt: {fb}\nJavítsd ki úgy, hogy minden idézet pontosan egyezzen az eredeti szöveggel." if fb else "")
    return ("Az alábbi magyar nyelvű hallgatói értékelést kell aspektusalapú véleményelemzéssel feldolgoznod.\n\n"
        "Bontsd a szöveget a lehető legkisebb önálló értékelő állításokra. Minden állításhoz pontosan egy kategóriát és egy polaritást rendelj.\n\n"
        "Kategóriák (csak ezeket használhatod):\n" + onto + "\n\nBesorolási segédlet:\n" + dis + "\n\n"
        "Idézési előírás: minden opinion_span az eredeti szöveg egyetlen összefüggő, betűre pontos részlete legyen. "
        "Ne javíts helyesírást vagy írásjelet, ne hagyj ki és ne adj hozzá szót, ne fűzz össze távoli szövegrészeket. "
        "Ha valamit nem lehet pontos idézettel visszaadni, hagyd el.\n\n"
        "További előírások: a vegyes polaritású részt tovább kell bontani; a polarity positive, negative vagy neutral; "
        "a sentiment_score negatív véleménynél 0-nál kisebb, pozitívnál nagyobb, semlegesnél 0 körüli; "
        "a kategória megállapításához a teljes szöveget vedd figyelembe; nem értékelő, csak leíró részletből ne készíts véleményt; "
        "értékelő állítás hiányában üres listát adj vissza." + fbk + "\n\nA FELDOLGOZANDÓ SZÖVEG:\n" + text)

# Flat baseline: whole-comment aspect/polarity labelling, no atomic segmentation, no spans
FLAT_SCHEMA = {"type": "object", "properties": {"labels": {"type": "array", "items": {"type": "object", "properties": {
    "aspect": {"type": "string", "enum": VALID_ASPECTS}, "polarity": {"type": "string", "enum": ["positive", "negative", "neutral"]}},
    "required": ["aspect", "polarity"], "additionalProperties": False}}}, "required": ["labels"], "additionalProperties": False}
def flat_prompt(text):
    onto = "\n".join(f"- {a}: {d}" for a, d in ONTOLOGY); dis = "\n".join(f"{i+1}. {r}" for i, r in enumerate(RULES))
    return ("Olvasd el az alábbi magyar hallgatói visszajelzést egészként, és add meg, mely ontológiai aspektusokat értékeli, milyen polaritással.\n"
        "Ne bontsd a szöveget részekre és ne idézz; minden aspektus–polaritás párt legfeljebb egyszer adj meg. "
        "Ha a szöveg egy aspektusról pozitív és negatív értékelést is tartalmaz, mindkét párt add meg. Értékelés hiányában üres listát adj.\n\n"
        "ONTOLÓGIA\n" + onto + "\n\nHATÁR- ÉS BESOROLÁSI SZABÁLYOK\n" + dis + "\n\nSZÖVEG:\n" + text)

# Ablation: no ontology guidance during extraction (free aspect labels), ontology applied post hoc
def open_schema():
    return {"type": "object", "properties": {"opinions": {"type": "array", "items": {"type": "object", "properties": {
        "topic": {"type": "string"}, "opinion_span": {"type": "string"},
        "polarity": {"type": "string", "enum": ["positive", "negative", "neutral"]}, "sentiment_score": {"type": "number"}},
        "required": ["topic", "opinion_span", "polarity", "sentiment_score"], "additionalProperties": False}}},
        "required": ["opinions"], "additionalProperties": False}
def open_prompt(text, fb=None):
    p = absa_prompt(text, fb)
    a = p.index("ONTOLÓGIA\n"); b = p.index("KRITIKUS IDÉZÉSI SZABÁLY")
    p = p[:a] + "TÉMACÍMKE\nMinden gondolategységhez adj egy rövid (1–4 szavas) saját témacímkét (topic), amely megnevezi, mit értékel a hallgató.\n\n" + p[b:]
    return p.replace("3. Egy opinion pontosan egy aspectet kaphat.", "3. Egy opinion pontosan egy témacímkét kaphat.").replace(
        "a megfelelő aspect megállapításához", "a megfelelő témacímke megállapításához").replace(
        "egy aspectet és egy polaritást tartalmazzon", "egy témát és egy polaritást tartalmazzon")
MAP_SCHEMA = {"type": "object", "properties": {"mapped": {"type": "array", "items": {"type": "object", "properties": {
    "i": {"type": "integer"}, "aspect": {"type": "string", "enum": VALID_ASPECTS}}, "required": ["i", "aspect"], "additionalProperties": False}}},
    "required": ["mapped"], "additionalProperties": False}
def map_prompt(items):
    onto = "\n".join(f"- {a}: {d}" for a, d in ONTOLOGY)
    lines = "\n".join(f"{i}. [{t}] {s}" for i, (t, s) in enumerate(items))
    return ("Rendeld az alábbi, szabad témacímkével ellátott hallgatói véleményrészleteket a megadott ontológia pontosan egy aspektusához.\n\n"
            "ONTOLÓGIA\n" + onto + "\n\nRÉSZLETEK (sorszám. [témacímke] idézet):\n" + lines)
