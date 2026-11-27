"""Robustness experiments for IPM-D-26-04293 revision: gateway client, cache, prompts copied
verbatim from oke_absa_reporting_pipeline_v2.24.Rmd (sections 1.4, 3.1, 4.9.1, 10.2)."""
import os, json, time, hashlib, threading, random, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
URL = "https://ai-gateway.vercel.sh/v1/chat/completions"
_lock = threading.Lock()

def _key(d): return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]

def load_cache(path):
    c = {}
    if os.path.exists(path):
        for l in open(path, encoding="utf-8"):
            try: r = json.loads(l); c[r["key"]] = r
            except Exception: pass
    return c

def call(model, system, user, schema, schema_name, reasoning=None, replicate=0, cache_path=None, cache=None, timeout=600, tries=5):
    req = {"model": model, "system": system, "user": user, "schema": schema, "reasoning": reasoning, "rep": replicate}
    k = _key(req)
    if cache is not None and k in cache and cache[k].get("ok"): return cache[k]
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
    body = {"model": model, "messages": msgs,
            "response_format": {"type": "json_schema", "json_schema": {"name": schema_name, "schema": schema, "strict": True}}}
    if reasoning: body["reasoning_effort"] = reasoning
    err = None
    for a in range(tries):
        t0 = time.time()
        try:
            r = requests.post(URL, headers={"Authorization": "Bearer " + os.environ["AI_GATEWAY_API_KEY"]}, json=body, timeout=timeout)
            if r.status_code == 200:
                j = r.json(); txt = j["choices"][0]["message"]["content"]
                obj = json.loads(txt)
                rec = {"key": k, "ok": True, "model": model, "rep": replicate, "obj": obj, "usage": j.get("usage", {}), "latency": time.time() - t0}
                break
            err = f"{r.status_code} {r.text[:200]}"
        except Exception as e:
            err = repr(e)[:200]
        time.sleep(2 * (a + 1) + random.random())
    else:
        rec = {"key": k, "ok": False, "model": model, "rep": replicate, "error": err}
    if cache_path:
        with _lock:
            with open(cache_path, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if cache is not None: cache[k] = rec
    return rec

def pmap(fn, items, workers=16):
    out = [None] * len(items)
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(fn, it): i for i, it in enumerate(items)}
        for f in as_completed(futs): out[futs[f]] = f.result()
    return out

# ----------------------------------------------------------------- ontology (Rmd 1.4)
ONTOLOGY = [
 ("Tartalom és módszertan", "A tananyag szakmai tartalma, relevanciája, érthetősége, a magyarázatok és példák minősége, valamint az alkalmazott oktatási módszerek és tanulási feladatok tanulást támogató jellege. Nem ide tartoznak a számonkérési követelmények, pontozási vagy értékelési szabályok."),
 ("Strukturáltság és kurzusdesign", "A kurzus egészének felépítése, sorrendje, ütemezése, koherenciája, tervezhetősége, valamint a tanulási folyamat és a tananyagegységek szervezése."),
 ("Oktató jelenléte és támogatás", "Az oktató elérhetősége, felkészültsége, rendelkezésre állása, segítségnyújtása, reagálása, a hallgatói kérdések és problémák kezelése, valamint a tanulási folyamat személyes támogatása."),
 ("Interakció és bevonódás", "Az oktató–hallgató és hallgató–hallgató interakció, az aktív részvétel lehetősége, a bevonás, közös munka, együttműködés és tanórai aktivitás."),
 ("Tanulást segítő digitális környezet", "A digitális platformok, Moodle- és Teams-felületek, online tananyagok és eszközök hozzáférhetősége, használhatósága, szervezettsége, átláthatósága, követhetősége és technikai megbízhatósága. A tananyag szakmai vagy pedagógiai minősége nem ide, hanem a Tartalom és módszertan kategóriába tartozik."),
 ("Értékelési rendszer és visszacsatolás", "A tantárgy teljesítési követelményei, számonkérései, beadandói, vizsgái, pontozása, osztályozása, értékelési kritériumai, értékeléshez kapcsolódó határidői, a félév végi jegy kialakítása, az értékelés következetessége és igazságossága, valamint a teljesítményre adott visszajelzés rendszere."),
 ("Érzelmi és pszichológiai biztonság", "Az oktatási helyzetben megélt érzelmi és pszichológiai biztonság, a tiszteletteljes bánásmód és kommunikáció, empátia vagy türelmetlenség, nyitottság a hallgatói kérdésekre és problémákra, agresszivitás, provokáció, megszégyenítés, fenyegetés, félelemkeltés, diszkriminatív vagy méltatlan bánásmód, illetve hatalommal való visszaélés."),
 ("Közösségi beágyazottság", "Az összetartozás érzése, a közösségi kapcsolódás, csoportkohézió, társas integráció, valamint az egyetemi, szakmai vagy hallgatói közösségbe való beilleszkedés élménye."),
]
VALID_ASPECTS = [a for a, _ in ONTOLOGY]
RULES = [
 "A tananyag tartalma, szakmai relevanciája, magyarázatok, példák, tanulási célú feladatok és oktatási módszerek -> Tartalom és módszertan.",
 "A teljesítési követelmények, beadandók mint számonkérési elemek, vizsgák, pontozás, osztályozás, értékelési kritériumok, értékelési határidők és a jegy kialakítása -> Értékelési rendszer és visszacsatolás.",
 "Ha egy feladat azért kerül említésre, mert segíti vagy nem segíti a tanulást, akkor Tartalom és módszertan; ha teljesítési követelményként, pontozott beadandóként vagy számonkérésként, akkor Értékelési rendszer és visszacsatolás.",
 "A kurzus egészének sorrendje, ütemezése, felépítése és szervezése -> Strukturáltság és kurzusdesign.",
 "Az oktató elérhetősége, segítségnyújtása, reagálása, felkészültsége és személyes tanulástámogatása -> Oktató jelenléte és támogatás.",
 "Aktív részvétel, beszélgetés, bevonás, csoportmunka és oktató-hallgató vagy hallgató-hallgató interakció -> Interakció és bevonódás.",
 "Moodle, Teams vagy más digitális felület hozzáférhetősége, szervezettsége, használhatósága és technikai működése -> Tanulást segítő digitális környezet.",
 "Megalázás, agresszivitás, félelemkeltés, tiszteletlenség, fenyegetés, diszkriminatív vagy méltatlan bánásmód, illetve hatalommal való visszaélés -> Érzelmi és pszichológiai biztonság.",
 "Összetartozás, közösségi integráció, csoportkohézió és hallgatói vagy szakmai közösséghez tartozás -> Közösségi beágyazottság.",
]
ABSA_SYSTEM = ("Te magyar felsőoktatási hallgatói visszajelzéseket elemző Aspect-Based Sentiment Analysis szakértő vagy. "
               "A megadott humán definiált ontológiát pontosan használd. A szöveget atomikus értékelő gondolategységekre bontsd. "
               "Az opinion_span minden esetben az eredeti szöveg karakter szerint változatlan, folytonos részlete legyen. "
               "Soha ne javítsd vagy fogalmazd át az idézetet.")

def absa_schema(aspects=VALID_ASPECTS):
    return {"type": "object", "properties": {"opinions": {"type": "array", "items": {"type": "object", "properties": {
        "aspect": {"type": "string", "enum": list(aspects)}, "opinion_span": {"type": "string"},
        "polarity": {"type": "string", "enum": ["positive", "negative", "neutral"]},
        "sentiment_score": {"type": "number"}},
        "required": ["aspect", "opinion_span", "polarity", "sentiment_score"], "additionalProperties": False}}},
        "required": ["opinions"], "additionalProperties": False}

def absa_prompt(text, feedback=None, ontology=ONTOLOGY, rules=RULES):
    onto = "\n".join(f"- {a}: {d}" for a, d in ontology)
    dis = "\n".join(f"{i+1}. {r}" for i, r in enumerate(rules))
    fb = (f"\n\nAZ ELŐZŐ KÍSÉRLET VALIDÁCIÓS HIBÁJA:\n{feedback}\nAz eredeti szöveget dolgozd fel újra úgy, hogy ez a hiba ne ismétlődjön meg." if feedback else "")
    return ("Végezz ontológiavezérelt Aspect-Based Sentiment Analysis elemzést az alábbi magyar hallgatói visszajelzésen.\n\n"
        "CÉL\nA szöveget atomikus gondolategységekre bontsd. Egy gondolategység egyetlen önállóan értelmezhető értékelő állítást, egy aspectet és egy polaritást tartalmazzon.\n\n"
        "ONTOLÓGIA\n" + onto + "\n\nHATÁR- ÉS BESOROLÁSI SZABÁLYOK\n" + dis + "\n\n"
        "KRITIKUS IDÉZÉSI SZABÁLY\nAz opinion_span MUST BE A VERBATIM, EXACT SUBSTRING of the original text.\n"
        "- Az opinion_span karakterről karakterre pontosan szerepeljen az eredeti szövegben.\n- Tilos átfogalmazni.\n- Tilos helyesírást javítani.\n- Tilos nyelvtant javítani.\n- Tilos írásjeleket megváltoztatni.\n- Tilos szavakat hozzáadni.\n- Tilos szavakat elhagyni a kiválasztott idézeten belül.\n- Tilos két nem szomszédos szövegrészt egy idézetté összevonni.\n"
        "- Az atomizálás érdekében megválaszthatod az idézet kezdő- és végpontját, de a kiválasztott folytonos szövegrészen belül SEMMILYEN karaktert nem változtathatsz meg.\n"
        "- Minden opinion_span egyetlen folytonos copy-paste részlet legyen az eredeti szövegből.\n- Válaszadás előtt ellenőrizd, hogy minden opinion_span szó szerint megtalálható-e az eredeti szövegben.\n"
        "- Ha egy vélemény nem adható vissza pontos, folytonos eredeti idézettel, hagyd ki.\n\n"
        "TOVÁBBI KÖTELEZŐ SZABÁLYOK\n"
        "1. Ha egy mondat vagy mondatrész több külön értékelést tartalmaz, bontsd atomikus gondolategységekre.\n"
        "2. Ha ugyanazon szövegrész két külön témáról beszél, külön opinion elemeket hozz létre.\n"
        "3. Egy opinion pontosan egy aspectet kaphat.\n4. A polarity csak positive, negative vagy neutral lehet.\n"
        "5. Mixed polarity nem megengedett. Ha egy szövegrész pozitív és negatív értékelést is tartalmaz, szegmentáld tovább.\n"
        "6. A sentiment_score legyen összhangban a polarity értékével: negative < 0; positive > 0; neutral közel 0.\n"
        "7. A teljes eredeti szöveg kontextusát használd a megfelelő aspect megállapításához, de az opinion_span kizárólag pontos idézet lehet.\n"
        "8. Pusztán leíró, azonosító vagy az oktatási tapasztalatot nem értékelő részleteket ne hozz létre opinionként.\n"
        "9. Ha nincs értékelő állítás, az opinions tömb legyen üres.\n" + fb +
        "\n\nEREDETI SZÖVEG – EHHEZ KÉPEST KELL AZ IDÉZETEKNEK BETŰ SZERINT EGYEZNIÜK:\n" + text)

def validate(obj, text, aspects=VALID_ASPECTS):
    errs, clean = [], []
    for i, op in enumerate(obj.get("opinions", []) or []):
        e = []
        if op.get("aspect") not in aspects: e.append(f"{i+1}. opinion: érvénytelen aspect")
        sp = op.get("opinion_span") or ""
        if not sp: e.append(f"{i+1}. opinion: üres opinion_span")
        elif sp not in text: e.append(f"{i+1}. opinion: az opinion_span NEM pontos részszöveg: [{sp}]")
        pol = str(op.get("polarity", "")).lower()
        if pol not in ("positive", "negative", "neutral"): e.append(f"{i+1}. opinion: érvénytelen polarity")
        if e: errs += e
        else: clean.append({**op, "polarity": pol})
    return errs, clean

def run_absa(model, text, reasoning=None, replicate=0, cache_path=None, cache=None, prompt_fn=absa_prompt, system=ABSA_SYSTEM, max_attempts=3, aspects=VALID_ASPECTS):
    fb = None; usage = []; lat = 0
    for a in range(max_attempts):
        r = call(model, system, prompt_fn(text, fb), absa_schema(aspects), "oke_absa_atomic", reasoning, replicate * 10 + a, cache_path, cache)
        if not r["ok"]: return {"ok": False, "error": r.get("error"), "attempts": a + 1, "usage": usage}
        usage.append(r.get("usage", {})); lat += r.get("latency", 0)
        errs, clean = validate(r["obj"], text, aspects)
        if not errs: return {"ok": True, "opinions": clean, "attempts": a + 1, "usage": usage, "latency": lat}
        fb = "; ".join(errs)
    return {"ok": True, "opinions": clean, "attempts": max_attempts, "usage": usage, "latency": lat, "residual_errors": len(errs)}
