# Nine-Source Label-Distribution Baseline

Generated: 2026-12-09T20:21:28.175838+00:00

This is a label-distribution audit. It does not train models, modify
datasets or labels, union Chapman conflict groups, or force Brugada
categories into the Challenge ontology.

## 1. Role-separated inventories

### A. Training and auxiliary diagnostic inventory

| Dataset | Records | Patients | Native system |
|---|---:|---:|---|
| cpsc_2018 | 6877 | unknown | SNOMED-CT |
| cpsc_2018_extra | 3453 | unknown | SNOMED-CT |
| georgia | 10344 | unknown | SNOMED-CT |
| ptb | 549 | 290 | clinical free text |
| ptb-xl | 21799 | 18869 | SCP-ECG |
| incart | 75 | 32 | clinical diagnosis text |
| chapman_ningbo | 45151 | 45151 | SNOMED-CT |

### B. External validation inventory

| Dataset | Records | Patients | Native system |
|---|---:|---:|---|
| ludb | 200 | 200 | human-readable category |
| brugada_huca | 363 | 363 | Brugada category |

The inventories are kept separate. Records in the external-validation
inventory are not included in combined training prevalence.

PTB has 290 patient directories; official documentation lists 294
subjects because four subject numbers are unused. CPSC, CPSC-Extra, and
Georgia do not expose patient identifiers at record level.

## 2. Raw versus deduplicated cohort

- Raw training/auxiliary records: **88248**.
- Deduplicated training/auxiliary records: **87065**.
- Raw external-validation records: **563**.
- Deduplicated external-validation records: **559**.
- CPSC/CPSC-Extra/Georgia canonical records with resolved labels: **19578**.
- Chapman unique records after exact file-duplicate collapse: **45064**.

The raw figures describe each source as released. The deduplicated
figures estimate the unique available ECG cohort; they are not a
patient-level global count because patient identifiers are not shared
across datasets. CPSC/CPSC-Extra/Georgia deduplication uses canonical
records with resolved labels and excludes the unresolved conflict groups.
PTB-XL uses the deduplicated 1.0.3 release; Chapman collapses 87 exact
file-duplicate groups; Brugada-HUCA collapses 4 duplicate groups.

## 3. Native label distributions

Every observed native code or category, with record and patient counts,
is in `native_label_distribution.csv`. Per-dataset harmonised class
distributions are in `harmonised_class_distribution.csv`.

Key native systems:
- CPSC/CPSC-Extra/Georgia/Chapman: SNOMED-CT.
- PTB-XL: SCP-ECG statements.
- PTB/INCART: clinical free text.
- LUDB: human-readable cardiologist categories.
- Brugada-HUCA: five Brugada-specific categories.

## 4. Harmonised classes

The current rule-based harmonisation keeps CRBBB, RBBB, and IRBBB separate;
maps VPB/ventricular ectopy to a broad PVC class and SVPB to a broad PAC
class; maps MI subtypes to a broad MI class; and keeps ST/T classes
separate where possible. This is a proposed analysis ontology, not a
clinical adjudication.

## 5. Combined support and dataset contribution

`combined_class_support.csv` contains raw and deduplicated support for
training/auxiliary and external-validation inventories, including the
number of datasets supporting each class and the per-dataset contribution.

## 6. Rare and absent classes

- `UNMAPPED`: deduplicated support 0, 4 datasets, status `absent_from_deduplicated_cohort`.
- `Myocarditis`: deduplicated support 5, 1 datasets, status `rare`.
- `Valve disease`: deduplicated support 12, 1 datasets, status `rare`.
- `Cardiomyopathy/HF`: deduplicated support 26, 1 datasets, status `rare`.
- `ILBBB`: deduplicated support 188, 4 datasets, status `supported`.
- `Brady`: deduplicated support 253, 3 datasets, status `supported`.
- `LPR`: deduplicated support 392, 2 datasets, status `supported`.
- `BBB`: deduplicated support 523, 3 datasets, status `supported`.
- `STE`: deduplicated support 529, 5 datasets, status `supported`.
- `RAD`: deduplicated support 934, 3 datasets, status `supported`.
- `LBBB`: deduplicated support 1434, 5 datasets, status `supported`.
- `PR`: deduplicated support 1478, 3 datasets, status `supported`.
- `LQRSV`: deduplicated support 1598, 3 datasets, status `supported`.
- `CRBBB`: deduplicated support 1728, 4 datasets, status `supported`.
- `NSIVCB`: deduplicated support 1759, 4 datasets, status `supported`.
- `IRBBB`: deduplicated support 1813, 4 datasets, status `supported`.
- `LQT`: deduplicated support 1900, 4 datasets, status `supported`.
- `Ischemia`: deduplicated support 1994, 4 datasets, status `supported`.
- `QAb`: deduplicated support 2065, 4 datasets, status `supported`.
- `LAnFB`: deduplicated support 2183, 3 datasets, status `supported`.

Rare is defined as fewer than **100** deduplicated records.
Absence from a dataset means the class was not observed, not that it was
clinically excluded. `UNMAPPED` is a terminology bucket, not a diagnostic
class, and is shown only to make the residual explicit.

## 7. Co-occurrence

Top harmonised-class co-occurrence pairs are in
`cooccurrence_top_pairs.csv`, separately for raw and deduplicated
training/auxiliary records. Co-occurrence is descriptive and does not
imply a causal or hierarchical relationship.

## 8. Unmapped and uncertain terminology

- Unmapped terminology rows: **37**.
- Chapman/Ningbo has 43 SNOMED codes without a full-name mapping in
  `ConditionNames_SNOMED-CT.csv`; those codes are preserved in
  `unmapped_terminology.csv` and in the additional-dataset audit.
- PTB and INCART are free-text sources; their mappings are inference
  rules and should be reviewed before supervised use.

## 9. Chapman duplicate-conflict groups

**43** Chapman/Ningbo exact file-duplicate groups
have differing annotation sets. They are listed in
`chapman_duplicate_conflict_groups.csv` and are not unioned or resolved.
Examples include AF vs AFL, VPB vs PVC, and RBBB vs CRBBB.

## 10. Brugada-HUCA categories

| Category | Records | % |
|---|---:|---:|
| brugada | 162 | 44.6% |
| any_basal_pattern | 46 | 12.7% |
| basal_pattern_1 | 27 | 7.4% |
| basal_pattern_2 | 7 | 1.9% |
| sudden_death | 11 | 3.0% |

Brugada categories are reported separately and are not part of the
Challenge 27-class ontology.

## 11. Practical implications

1. Use raw prevalence to describe each source; use deduplicated prevalence
   for estimates of the unique available cohort.
2. Do not sum patient counts across datasets; patient identifiers are not
   shared globally.
3. Treat PTB/INCART mappings as provisional and review them before training.
4. Keep Chapman duplicate-conflict groups out of any automatic label union.
5. Keep Brugada-HUCA in a separate Brugada-specific validation stream.
6. Establish the final supervised cohort only after this label baseline is
   accepted and the manual annotation review is complete.

## 12. Decisions requiring approval

- Accept the proposed harmonised analysis ontology.
- Accept the raw/deduplicated reporting split as the cohort baseline.
- Decide whether PTB/INCART free-text mappings are sufficiently reliable.
- Decide how to handle the 43 Chapman duplicate-conflict groups.
- Decide whether LUDB and Brugada-HUCA remain external-only.

## Artifacts

- `results/tables/label_distribution_analysis/`
- `results/reports/label_distribution_analysis.md`

