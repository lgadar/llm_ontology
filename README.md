# Turning Unstructured Textual Feedback into Traceable Problem Priorities: An Ontology-Guided LLM Pipeline and Its Validation

**László Gadár, Éva Bodnár, János Abonyi**

Supplementary materials for the manuscript submitted to *Information Processing & Management*.

## Overview

The pipeline combines ontology-guided aspect-based sentiment analysis, data-driven sub-aspect taxonomy induction, and rubric-guided severity assessment to transform open-ended feedback into traceable problem priorities. The higher education case study identifies 84 problem categories from 1,781 comments across a corpus of 7,124 atomic opinion units. Prevalence, potential exposure and severity support descriptive problem mapping and intervention prioritization, not causal diagnosis.

## Highlights

- Ontology-guided LLM pipeline maps open-text feedback to traceable problem priorities.
- Adjudicated human coding validates segmentation, aspect, polarity and sub-aspects.
- Results are stable across repeated runs, prompt variants and five language models.
- Baselines show that segmentation adds traceability rather than label accuracy.
- Rankings follow prevalence; the map supports prioritization, not causal diagnosis.

## Contents

| Directory | Materials |
| --- | --- |
| [Prompts](Prompts/) | Five production prompt templates, JSON schemas, ontology definitions, boundary rules, English translations, validation prompt variants and model settings. |
| [Ontology](Ontology/) | [Taxonomy](Ontology/subaspect_taxonomy_en.csv), [complete category indicators](Ontology/problem_categories_indicators_en.csv), Hungarian originals, RDF/Turtle representation and SPARQL competency queries. |
| [Tables](Tables/) | Aggregated results of human validation, model and prompt robustness, baseline comparisons, severity agreement, ranking sensitivity and computational costs. The T-number prefixes refer to the corresponding manuscript tables. |
| [Code](Code/) | [Paper-facing R Markdown source](Code/paper_analysis_pipeline.rmd), Python validation and baseline routines, and [human annotation instructions](Code/S2_annotation_instructions.md). |

The complete taxonomy contains 93 substantive, polarity-neutral sub-aspects and eight residual categories. Of these, 84 substantive sub-aspects contain negative opinions and constitute the reported problem categories. The complete risk and impact indicators underlying Tables 10 and 12 are provided in the Ontology directory.

## Data availability and reproducibility

The production model is `gpt-5.6-sol`; GPT-5.2 is the model of the first submission and one of the comparison models. Original Hungarian prompts are preserved alongside English reading translations.

The raw feedback corpus and restricted annotation records cannot be publicly released for confidentiality reasons. The R Markdown document is a curated source-code record with a reconstructed decision layer, not a standalone executable replication package. Some historical validation runners are unavailable; the code and aggregate tables support methodological inspection and verification of the reported indicators.

## Citation

Please cite the associated manuscript. Bibliographic details and DOI will be added upon publication.
