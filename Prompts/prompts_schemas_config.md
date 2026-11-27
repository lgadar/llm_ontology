# Production prompt library — original source (pipeline v2.26)

Source: `oke_absa_reporting_pipeline_v2.26.Rmd`, manuscript revision, Sections 2–4 and Appendix B. The following excerpts preserve the original R prompt builders, strings, JSON-schema definitions, and system messages; code-fence language markers are normalized for GitHub. Runtime placeholders (comments, quotes, category lists and validation feedback) are populated by the pipeline, not included here. The excerpts are documentation, not a standalone executable pipeline. The Hungarian instructions and labels are the experimental originals; the severity instructions are already English. See [English translation](production_prompts_en.md) for reading assistance. No original feedback records are included.

## Configuration

| Stage | Prompt version | Default model | Reasoning effort |
|---|---|---|---|
| Atomic ABSA | `absa_atomic_v2.0` | `gpt-5.6-sol` | low |
| Taxonomy discovery | `taxonomy_discovery_balanced_v2.0` | `gpt-5.6-sol` | high |
| Taxonomy consolidation | `taxonomy_consolidation_balanced_v2.0` | `gpt-5.6-sol` | high |
| Sub-aspect classification | `subaspect_classification_v2.0` | `gpt-5.6-sol` | low |
| Severity rating | `severity_consequence_only_v2.0` | `gpt-5.6-sol` | xhigh |

Rmd Section 1.1: embedding model `text-embedding-3-large`; 40 representatives (target 20 per polarity), maximum 700 unique quotes embedded per aspect/polarity; 4–12 substantive sub-aspects plus `OTHER_TOO_VAGUE`; classification batch size 30; up to 20 representative negative quotes for severity; sentiment weight 0.20; taxonomy version `2024_25_2_v2_1`; Responses API `store = FALSE`. API retries 5, initial backoff 2 seconds, request timeout 300 seconds, embedding batch size 128. Temperature is not explicitly set. Default models may be overridden via environment variables; the manuscript identifies the production run.

## Ontology (Section 1.4)

## 1.4. Pedagógiai ontológia emberi definiálása

```r
ONTOLOGY <- tibble::tribble(
  ~aspect, ~definition,
  "Tartalom és módszertan",
  "A tananyag szakmai tartalma, relevanciája, érthetősége, a magyarázatok és példák minősége, valamint az alkalmazott oktatási módszerek és tanulási feladatok tanulást támogató jellege. Nem ide tartoznak a számonkérési követelmények, pontozási vagy értékelési szabályok.",

  "Strukturáltság és kurzusdesign",
  "A kurzus egészének felépítése, sorrendje, ütemezése, koherenciája, tervezhetősége, valamint a tanulási folyamat és a tananyagegységek szervezése.",

  "Oktató jelenléte és támogatás",
  "Az oktató elérhetősége, felkészültsége, rendelkezésre állása, segítségnyújtása, reagálása, a hallgatói kérdések és problémák kezelése, valamint a tanulási folyamat személyes támogatása.",

  "Interakció és bevonódás",
  "Az oktató–hallgató és hallgató–hallgató interakció, az aktív részvétel lehetősége, a bevonás, közös munka, együttműködés és tanórai aktivitás.",

  "Tanulást segítő digitális környezet",
  "A digitális platformok, Moodle- és Teams-felületek, online tananyagok és eszközök hozzáférhetősége, használhatósága, szervezettsége, átláthatósága, követhetősége és technikai megbízhatósága. A tananyag szakmai vagy pedagógiai minősége nem ide, hanem a Tartalom és módszertan kategóriába tartozik.",

  "Értékelési rendszer és visszacsatolás",
  "A tantárgy teljesítési követelményei, számonkérései, beadandói, vizsgái, pontozása, osztályozása, értékelési kritériumai, értékeléshez kapcsolódó határidői, a félév végi jegy kialakítása, az értékelés következetessége és igazságossága, valamint a teljesítményre adott visszajelzés rendszere.",

  "Érzelmi és pszichológiai biztonság",
  "Az oktatási helyzetben megélt érzelmi és pszichológiai biztonság, a tiszteletteljes bánásmód és kommunikáció, empátia vagy türelmetlenség, nyitottság a hallgatói kérdésekre és problémákra, agresszivitás, provokáció, megszégyenítés, fenyegetés, félelemkeltés, diszkriminatív vagy méltatlan bánásmód, illetve hatalommal való visszaélés.",

  "Közösségi beágyazottság",
  "Az összetartozás érzése, a közösségi kapcsolódás, csoportkohézió, társas integráció, valamint az egyetemi, szakmai vagy hallgatói közösségbe való beilleszkedés élménye."
)

VALID_ASPECTS <- ONTOLOGY$aspect
```

# 2. Csomagok, könyvtárak és futási metaadatok

## Atomic ABSA (Section 3.1)

### 3.1.1. Strukturált output

```r

absa_schema <- list(
  type = "object",
  properties = list(
    opinions = list(
      type = "array",
      items = list(
        type = "object",
        properties = list(
          aspect = list(
            type = "string",
            enum = as.list(VALID_ASPECTS)
          ),
          opinion_span = list(
            type = "string"
          ),
          polarity = list(
            type = "string",
            enum = c(
              "positive",
              "negative",
              "neutral"
            )
          ),
          sentiment_score = list(
            type = "number",
            minimum = -1,
            maximum = 1
          )
        ),
        required = c(
          "aspect",
          "opinion_span",
          "polarity",
          "sentiment_score"
        ),
        additionalProperties = FALSE
      )
    )
  ),

  required = list("opinions"),
  additionalProperties = FALSE
)
```

### 3.1.2. Határesetek kezelése

```r

ABSA_DISAMBIGUATION_RULES <- c(

  paste0(
    "A tananyag tartalma, szakmai relevanciája, magyarázatok, példák, ",
    "tanulási célú feladatok és oktatási módszerek ",
    "-> Tartalom és módszertan."
  ),

  paste0(
    "A teljesítési követelmények, beadandók mint számonkérési elemek, ",
    "vizsgák, pontozás, osztályozás, értékelési kritériumok, ",
    "értékelési határidők és a jegy kialakítása ",
    "-> Értékelési rendszer és visszacsatolás."
  ),

  paste0(
    "Ha egy feladat azért kerül említésre, mert segíti vagy nem segíti a tanulást, ",
    "akkor Tartalom és módszertan; ",
    "ha teljesítési követelményként, pontozott beadandóként vagy számonkérésként, ",
    "akkor Értékelési rendszer és visszacsatolás."
  ),

  paste0(
    "A kurzus egészének sorrendje, ütemezése, felépítése és szervezése ",
    "-> Strukturáltság és kurzusdesign."
  ),

  paste0(
    "Az oktató elérhetősége, segítségnyújtása, reagálása, ",
    "felkészültsége és személyes tanulástámogatása ",
    "-> Oktató jelenléte és támogatás."
  ),

  paste0(
    "Aktív részvétel, beszélgetés, bevonás, csoportmunka és ",
    "oktató-hallgató vagy hallgató-hallgató interakció ",
    "-> Interakció és bevonódás."
  ),

  paste0(
    "Moodle, Teams vagy más digitális felület hozzáférhetősége, ",
    "szervezettsége, használhatósága és technikai működése ",
    "-> Tanulást segítő digitális környezet."
  ),

  paste0(
    "Megalázás, agresszivitás, félelemkeltés, tiszteletlenség, ",
    "fenyegetés, diszkriminatív vagy méltatlan bánásmód, ",
    "illetve hatalommal való visszaélés ",
    "-> Érzelmi és pszichológiai biztonság."
  ),

  paste0(
    "Összetartozás, közösségi integráció, csoportkohézió és ",
    "hallgatói vagy szakmai közösséghez tartozás ",
    "-> Közösségi beágyazottság."
  )
)
```

### 3.1.3. ABSA ontology prompt

```r

build_ontology_block <- function() {

  paste(
    paste0(
      "- ",
      ONTOLOGY$aspect,
      ": ",
      ONTOLOGY$definition
    ),
    collapse = "\n"
  )
}


build_disambiguation_block <- function() {

  paste(
    paste0(
      seq_along(ABSA_DISAMBIGUATION_RULES),
      ". ",
      ABSA_DISAMBIGUATION_RULES
    ),
    collapse = "\n"
  )
}


ABSA_SYSTEM_PROMPT <- paste0(

  "Te magyar felsőoktatási hallgatói visszajelzéseket elemző ",
  "Aspect-Based Sentiment Analysis szakértő vagy. ",

  "A megadott humán definiált ontológiát pontosan használd. ",

  "A szöveget atomikus értékelő gondolategységekre bontsd. ",

  "Az opinion_span minden esetben az eredeti szöveg ",
  "karakter szerint változatlan, folytonos részlete legyen. ",

  "Soha ne javítsd vagy fogalmazd át az idézetet."
)


build_absa_prompt <- function(
    text,
    validation_feedback = NULL
) {

  feedback_block <-
    if (
      !is.null(validation_feedback) &&
      nzchar(validation_feedback)
    ) {

      paste0(
        "\n\nAZ ELŐZŐ KÍSÉRLET VALIDÁCIÓS HIBÁJA:\n",
        validation_feedback,
        "\nAz eredeti szöveget dolgozd fel újra úgy, hogy ez a hiba ne ismétlődjön meg."
      )

    } else {

      ""
    }


  paste0(

    "Végezz ontológiavezérelt Aspect-Based Sentiment Analysis elemzést ",
    "az alábbi magyar hallgatói visszajelzésen.\n\n",


    "CÉL\n",
    "A szöveget atomikus gondolategységekre bontsd. ",
    "Egy gondolategység egyetlen önállóan értelmezhető értékelő állítást, ",
    "egy aspectet és egy polaritást tartalmazzon.\n\n",


    "ONTOLÓGIA\n",
    build_ontology_block(),
    "\n\n",


    "HATÁR- ÉS BESOROLÁSI SZABÁLYOK\n",
    build_disambiguation_block(),
    "\n\n",


    "KRITIKUS IDÉZÉSI SZABÁLY\n",

    "Az opinion_span MUST BE A VERBATIM, EXACT SUBSTRING of the original text.\n",

    "- Az opinion_span karakterről karakterre pontosan szerepeljen az eredeti szövegben.\n",

    "- Tilos átfogalmazni.\n",
    "- Tilos helyesírást javítani.\n",
    "- Tilos nyelvtant javítani.\n",
    "- Tilos írásjeleket megváltoztatni.\n",
    "- Tilos szavakat hozzáadni.\n",
    "- Tilos szavakat elhagyni a kiválasztott idézeten belül.\n",
    "- Tilos két nem szomszédos szövegrészt egy idézetté összevonni.\n",

    "- Az atomizálás érdekében megválaszthatod az idézet kezdő- és végpontját, ",
    "de a kiválasztott folytonos szövegrészen belül SEMMILYEN karaktert nem változtathatsz meg.\n",

    "- Minden opinion_span egyetlen folytonos copy-paste részlet legyen az eredeti szövegből.\n",

    "- Válaszadás előtt ellenőrizd, hogy minden opinion_span ",
    "szó szerint megtalálható-e az eredeti szövegben.\n",

    "- Ha egy vélemény nem adható vissza pontos, folytonos eredeti idézettel, hagyd ki.\n\n",


    "TOVÁBBI KÖTELEZŐ SZABÁLYOK\n",

    "1. Ha egy mondat vagy mondatrész több külön értékelést tartalmaz, bontsd atomikus gondolategységekre.\n",

    "2. Ha ugyanazon szövegrész két külön témáról beszél, külön opinion elemeket hozz létre.\n",

    "3. Egy opinion pontosan egy aspectet kaphat.\n",

    "4. A polarity csak positive, negative vagy neutral lehet.\n",

    "5. Mixed polarity nem megengedett. Ha egy szövegrész pozitív és negatív értékelést is tartalmaz, szegmentáld tovább.\n",

    "6. A sentiment_score legyen összhangban a polarity értékével: ",
    "negative < 0; positive > 0; neutral közel 0.\n",

    "7. A teljes eredeti szöveg kontextusát használd a megfelelő aspect megállapításához, ",
    "de az opinion_span kizárólag pontos idézet lehet.\n",

    "8. Pusztán leíró, azonosító vagy az oktatási tapasztalatot nem értékelő részleteket ne hozz létre opinionként.\n",

    "9. Ha nincs értékelő állítás, az opinions tömb legyen üres.\n",

    feedback_block,


    "\n\nEREDETI SZÖVEG – EHHEZ KÉPEST KELL AZ IDÉZETEKNEK BETŰ SZERINT EGYEZNIÜK:\n",

    text
  )
}
```

## Taxonomy schemas, discovery and consolidation (Sections 4.4–4.5)

## 4.4. Taxonómiafelfedezési és -konszolidációs sémák

```r
taxonomy_candidate_schema <- list(
  type = "object",
  properties = list(
    aspect = list(type = "string", enum = as.list(VALID_ASPECTS)),
    candidates = list(
      type = "array",
      minItems = 6,
      maxItems = 30,
      items = list(
        type = "object",
        properties = list(
          label = list(type = "string"),
          hint = list(type = "string")
        ),
        required = c("label", "hint"),
        additionalProperties = FALSE
      )
    )
  ),
  required = c("aspect", "candidates"),
  additionalProperties = FALSE
)

make_taxonomy_schema <- function(aspect_name) {
  list(
    type = "object",
    properties = list(
      aspect = list(type = "string", enum = list(aspect_name)),
      subaspects = list(
        type = "array",
        minItems = cfg$taxonomy$minimum_subaspects + 1,
        maxItems = cfg$taxonomy$maximum_subaspects + 1,
        items = list(
          type = "object",
          properties = list(
            label = list(type = "string"),
            definition = list(type = "string"),
            positive_manifestation = list(type = "string"),
            negative_manifestation = list(type = "string")
          ),
          required = c("label", "definition", "positive_manifestation", "negative_manifestation"),
          additionalProperties = FALSE
        )
      )
    ),
    required = c("aspect", "subaspects"),
    additionalProperties = FALSE
  )
}
```

## 4.5. Taxonómiapromptok

```r
format_polarized_quotes <- function(reps) {
  paste0(
    ifelse(reps$polarity == "positive", "[POZITÍV] ", "[NEGATÍV] "),
    reps$opinion_span,
    collapse = "\n"
  )
}

prompt_discover_candidates <- function(aspect_name, aspect_definition, reps) {
  paste0(
    "Feladat: egyetlen pedagógiai ABSA-aspecten belül fedezz fel visszatérő altémákat.\n\n",
    
    "NYELVI SZABÁLYOK:\n",
    "- A bemeneti reprezentáns idézetek magyar vagy angol nyelvűek lehetnek.\n",
    "- Az idézeteket jelentésük alapján, nyelvtől függetlenül értelmezd.\n",
    "- Minden általad létrehozott jelölt címke és jelentésmagyarázat magyar nyelvű legyen.\n",
    "- Angol nyelvű kategórianevet ne hozz létre.\n",
    "- Ha egy angol nyelvű idézethez tartozó jelenséget nevezel meg, annak magyar nyelvű kategórianevet adj.\n\n",
    
    "ASPECT: ", aspect_name, "\n",
    "ASPECT DEFINÍCIÓJA: ", aspect_definition, "\n\n",
    
    "A példák között pozitív és negatív vélemények is vannak. ",
    "Olyan altémákat keress, amelyek ugyanazon jelenség pozitív és negatív ",
    "megjelenését is képesek befogadni.\n\n",
    
    "SZABÁLYOK:\n",
    "1. A címkék legyenek polaritássemlegesek, rövid, újrahasználható főnévi szerkezetek.\n",
    "2. Tilos eleve negatív címkéket adni, például 'visszajelzés hiánya'. Helyette: 'visszajelzés minősége'.\n",
    "3. Egy címke több különböző idézetet fedjen le; ne legyen egy idézet = egy címke.\n",
    "4. Csak az adott aspect jelentéstartományán belül dolgozz.\n",
    "5. Javasolj 10–25 jelölt címkét és mindegyikhez rövid, magyar nyelvű jelentésmagyarázatot.\n",
    "6. A nagyon ritka vagy nem értelmezhető eseteket ne próbáld külön kategóriává emelni.\n\n",
    
    "KIEGYENSÚLYOZOTT REPREZENTÁNS IDÉZETEK:\n",
    format_polarized_quotes(reps)
  )
}

prompt_consolidate_taxonomy <- function(
    aspect_name,
    aspect_definition,
    candidates,
    reps
) {
  paste0(
    "Feladat: konszolidáld a jelölt altémákat stabil, pozitív és negatív ",
    "véleményekre egyaránt használható subaspect-taxonómiává.\n\n",
    
    "NYELVI SZABÁLYOK:\n",
    "- A bemeneti idézetek magyar vagy angol nyelvűek lehetnek.\n",
    "- A bemeneti jelölt címkék esetleg magyar vagy angol nyelven is megjelenhetnek.\n",
    "- A végleges taxonómia MINDEN subaspect-neve magyar nyelvű legyen.\n",
    "- A végleges definíciók, pozitív megjelenési leírások és negatív megjelenési leírások is magyar nyelvűek legyenek.\n",
    "- Ha valamely jelölt angol elnevezésű, annak jelentését őrizd meg, de magyar kategórianévvel add vissza.\n",
    "- Angol nyelvű végleges subaspect-nevet ne adj vissza.\n\n",
    
    "ASPECT: ", aspect_name, "\n",
    "ASPECT DEFINÍCIÓJA: ", aspect_definition, "\n\n",
    
    "KRITIKUS SZABÁLYOK:\n",
    "1. Adj ", cfg$taxonomy$minimum_subaspects, "–",
    cfg$taxonomy$maximum_subaspects,
    " érdemi subaspectet, valamint kötelezően az OTHER_TOO_VAGUE maradékkategóriát.\n",
    "2. A címkék polaritássemlegesek legyenek, hogy ugyanaz a konstrukció pozitív és negatív értékelést is kaphasson.\n",
    "3. A kategóriák legyenek egymástól megkülönböztethetők és lehetőleg ne fedjék át egymást.\n",
    "4. Minden subaspecthez adj magyar nyelvű definíciót, valamint rövid magyar nyelvű pozitív és negatív megjelenési leírást.\n",
    "5. Ne vezess be új témát a jelölteken, idézeteken és az aspect definícióján túl.\n",
    "6. Ha valamely jelölt valójában másik felső szintű aspecthez tartozhat, ",
    "ne próbáld erővel átnevezni: tartsd elkülöníthető kategóriaként. ",
    "A humán felülvizsgáló később áthelyezheti.\n",
    "7. Az OTHER_TOO_VAGUE definíciója legyen: túl általános, túl rövid vagy ",
    "a taxonómián belül megbízhatóan nem besorolható vélemény.\n\n",
    
    "JELÖLT CÍMKÉK:\n",
    jsonlite::toJSON(
      candidates,
      auto_unbox = TRUE,
      pretty = TRUE
    ),
    "\n\n",
    
    "REPREZENTÁNS IDÉZETEK:\n",
    format_polarized_quotes(reps)
  )
}
```

## Taxonomy system messages and API calls (Section 4.6)

```r
candidate_obj <- openai_responses_json(
    system_text = paste0(
      "Te pedagógiai szöveges visszajelzések taxonómiaépítésében jártas elemző vagy. ",
      "Különösen ügyelj a pozitív és negatív példák közös, polaritássemleges fogalmi rendszerére."
    ),
    user_text = prompt_discover_candidates(aspect_name, aspect_definition, reps),
    schema = taxonomy_candidate_schema,
    schema_name = paste0("taxonomy_candidates_", slugify(aspect_name)),
    model = cfg$models$taxonomy,
    reasoning_effort = cfg$models$reasoning_effort_taxonomy
  )

  taxonomy_obj <- openai_responses_json(
    system_text = paste0(
      "Te szigorú ontológia- és taxonómiakonszolidáló szakértő vagy. ",
      "A felső szintű aspectet nem változtathatod meg; egységes, polaritássemleges subaspecteket kell létrehoznod."
    ),
    user_text = prompt_consolidate_taxonomy(
      aspect_name,
      aspect_definition,
      candidate_obj$candidates,
      reps
    ),
    schema = make_taxonomy_schema(aspect_name),
    schema_name = paste0("taxonomy_", slugify(aspect_name)),
    model = cfg$models$taxonomy,
    reasoning_effort = cfg$models$reasoning_effort_taxonomy
  )
```


## Sub-aspect classification (Section 4.9.1)

### 4.9.1. Dinamikus klasszifikációs séma és prompt

```r
make_classification_schema <- function(labels) {
  list(
    type = "object",
    properties = list(
      assignments = list(
        type = "array",
        items = list(
          type = "object",
          properties = list(
            opinion_id = list(type = "string"),
            subaspect = list(type = "string", enum = as.list(labels)),
            confidence = list(type = "number", minimum = 0, maximum = 1)
          ),
          required = c("opinion_id", "subaspect", "confidence"),
          additionalProperties = FALSE
        )
      )
    ),
    required = list("assignments"),
    additionalProperties = FALSE
  )
}

build_classification_prompt <- function(aspect_name, taxonomy_rows, items_df) {
  taxonomy_text <- taxonomy_rows %>%
    transmute(
      label = subaspect_draft,
      definition = subaspect_definition_draft,
      positive_manifestation,
      negative_manifestation
    ) %>%
    jsonlite::toJSON(auto_unbox = TRUE, pretty = TRUE)

  item_text <- items_df %>%
    transmute(opinion_id, polarity, opinion_span) %>%
    jsonlite::toJSON(auto_unbox = TRUE, pretty = TRUE)

  paste0(
    "Feladat: rendeld minden atomikus gondolategységet pontosan egy subaspecthez.\n",
    "NYELVI SZABÁLYOK:\n",
    "- Az OPINION szövege magyar vagy angol nyelvű lehet.\n",
    "- A besorolást az opinion szemantikai jelentése alapján végezd, nyelvtől függetlenül.\n",
    "- A taxonómia kategórianevei magyar nyelvűek; ezeket pontosan, változtatás nélkül használd.\n",
    "- Ne fordítsd le és ne fogalmazd át a megadott subaspect-neveket.\n\n",
    "ASPECT: ", aspect_name, "\n\n",
    "SZABÁLYOK:\n",
    "1. Csak a megadott subaspect-címkéket használhatod.\n",
    "2. Egy opinion_id pontosan egyszer szerepeljen a kimenetben.\n",
    "3. Az atomikus gondolategység polaritása nem változtatja meg a subaspectet: ugyanaz a konstrukció lehet pozitív vagy negatív.\n",
    "4. Ha a vélemény túl általános vagy egyik definícióhoz sem illik megbízhatóan, használd az OTHER_TOO_VAGUE címkét.\n",
    "5. A confidence a subaspect-besorolás bizonyossága legyen 0 és 1 között.\n\n",
    "SUBASPECT-TAXONÓMIA:\n",
    taxonomy_text, "\n\n",
    "BESOROLANDÓ GONDOLATEGYSÉGEK:\n",
    item_text
  )
}
```

## Classification system message and API call (Section 4.9.2)

```r
obj <- openai_responses_json(
      system_text = paste0(
        "Te konzisztens taxonómiai osztályozó vagy. ",
        "A gondolategység atomikus, ezért pontosan egy subaspectet rendelj hozzá."
      ),
      user_text = build_classification_prompt(aspect_name, taxonomy_rows, items_df),
      schema = make_classification_schema(labels),
      schema_name = paste0("subaspect_assignment_", slugify(aspect_name)),
      model = cfg$models$classification,
      reasoning_effort = cfg$models$reasoning_effort_classification
    )
```


## Severity schema and prompt (Section 10.2)

## 10.2. Severity-séma és következményalapú prompt

```r
severity_schema <- list(
  type = "object",
  properties = list(
    subaspect_id = list(type = "string"),
    severity_1_10 = list(type = "number", minimum = 1, maximum = 10),
    rationale_short = list(type = "string")
  ),
  required = c("subaspect_id", "severity_1_10", "rationale_short"),
  additionalProperties = FALSE
)
```

```r
build_severity_prompt <- function(subaspect_id,
                                  aspect_name,
                                  subaspect_name,
                                  subaspect_definition,
                                  quotes) {
  quote_block <- paste0("- ", quotes, collapse = "\n")

  paste0(
    "You are a risk-management expert acting as a calibrated structured rater.\n\n",
    "TASK\n",
    "Estimate the severity of the underlying pedagogical problem represented by the category and quotations.\n",
    "Do not estimate frequency, prevalence, probability, or the number of affected courses. Those dimensions are deliberately not provided.\n\n",
    "SOURCE LANGUAGE\nHungarian.\n\n",
    "CATEGORY\n",
    "Subaspect ID: ", subaspect_id, "\n",
    "Aspect: ", aspect_name, "\n",
    "Subaspect: ", subaspect_name, "\n",
    "Definition: ", subaspect_definition, "\n\n",
    "SEVERITY DEFINITION\n",
    "Severity is the potential seriousness of the issue if it occurs. Consider:\n",
    "1. consequences for learning, progression, fairness and student well-being;\n",
    "2. the degree to which the issue can undermine the educational process;\n",
    "3. ethical, procedural, reputational or institutional consequences.\n\n",
    "Do not use the number of quotations as evidence of frequency. Quotations only provide semantic context.\n\n",
    "CALIBRATION RUBRIC\n",
    "1-2: very low — minor inconvenience with negligible educational consequence.\n",
    "3-4: low — noticeable but readily manageable disruption.\n",
    "5-6: moderate — recurring obstacle that meaningfully impairs learning or satisfaction.\n",
    "7-8: high — serious issue that substantially undermines learning, fairness, predictability or support.\n",
    "9-10: critical — severe ethical, psychological-safety, procedural or systemic failure with major potential consequences.\n\n",
    "REPRESENTATIVE NEGATIVE QUOTATIONS\n",
    quote_block, "\n\n",
    "Return a concise one-sentence rationale focused on potential consequences."
  )
}
```

## 10.3. Severity futtatása vagy cache-ből betöltése

```r
```

## Severity system message and API call (Section 10.3)

```r
obj <- openai_responses_json(
        system_text = paste0(
          "You are a calibrated severity evaluator for higher-education quality management. ",
          "You must assess consequence severity independently from frequency and exposure."
        ),
        user_text = build_severity_prompt(
          subaspect_id = row$subaspect_id,
          aspect_name = row$aspect_final,
          subaspect_name = row$subaspect_final,
          subaspect_definition = row$subaspect_definition,
          quotes = row$representative_quotes[[1]]
        ),
        schema = severity_schema,
        schema_name = "oke_subaspect_severity",
        model = cfg$models$severity,
        reasoning_effort = cfg$models$reasoning_effort_severity
      )
```


## Structured API request (Section 2.2)

```r
# Strukturált JSON választ kérő Responses API hívás
openai_responses_json <- function(
    system_text,
    user_text,
    schema,
    schema_name,
    model,
    reasoning_effort = "low"
) {

  payload <- list(

    model = model,

    input = list(
      list(
        role = "system",
        content = system_text
      ),
      list(
        role = "user",
        content = user_text
      )
    ),

    text = list(
      format = list(
        type = "json_schema",
        name = schema_name,
        strict = TRUE,
        schema = schema
      )
    ),

    reasoning = list(
      effort = reasoning_effort
    ),

    store = cfg$api$store
  )

  parsed <- openai_post(
    "/responses",
    payload
  )

  output_text <- extract_response_text(parsed)

  jsonlite::fromJSON(
    output_text,
    simplifyVector = FALSE
  )
}
```


## ABSA request and retry limit (Section 3.2.3)

```r
run_absa_one <- function(
    text_id,
    original_text,
    text_for_absa,
    max_validation_attempts = 3
) {

  validation_feedback <- NULL
  last_errors <- character()

  for (attempt in seq_len(max_validation_attempts)) {

    obj <- openai_responses_json(
      system_text = ABSA_SYSTEM_PROMPT,
      user_text = build_absa_prompt(
        text_for_absa,
        validation_feedback
      ),
      schema = absa_schema,
      schema_name = "oke_absa_atomic",
      model = cfg$models$absa,
      reasoning_effort = cfg$models$reasoning_effort_absa
    )
```
