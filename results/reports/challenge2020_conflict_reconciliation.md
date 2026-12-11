# Challenge 2020 — Duplicate ECG Annotations and Reconciliation Proposal

This is an investigation and proposal.  No original signal, annotation,
dedup artifact, canonical inventory, or modelling inventory was modified.

## 1. External evidence

### 1.1 Official PTB-XL duplicate policy

The PTB-XL PhysioNet page (version 1.0.3, published 9 Nov 2022) states:

> 1.0.2 Removed 36 records with identical raw waveform data (keeping in doubt
> records with higher ECG ID and preferentially removing records from test
> folds 9 and 10 ...).
>
> 1.0.3 Removed two further duplicates (former triplicates). Decided to report
> consensus labels for all duplicate records (also those modified in 1.0.2)
> as the samples were annotated as independent samples. The original labels
> of all duplicate records were appended to the 'record' field for later
> reference.

Source: <https://physionet.org/content/ptb-xl/1.0.3/> (official dataset release notes).

This is the strongest official evidence: PTB-XL **removed duplicate signals**
and used **consensus labels**, because the duplicates had been annotated as
independent samples. It did not blindly union the labels. The local v1.0.3
changelog also lists the exact drop/keep IDs and consensus derivations;
see `ptbxl_official_duplicates.csv`.

### 1.2 Official Challenge documentation

The Challenge 2020 paper (Perez Alday et al., *Physiological Measurement*, 2021,
<https://doi.org/10.1088/1361-6579/abc960>) states:

> The quality of the label depended on the clinical or research practices and
> included labels that were machine-generated, over-read by a single
> cardiologist, and adjudicated by multiple cardiologists.

And:

> We did not change the original data or labels from the databases, except ...
> to add approximate SNOMED CT codes as the diagnoses for the recordings ...

And, on equivalent classes:

> ... PAC and SVPB, PVC and VPB, CRBBB and RBBB are scored as if they were the
> same class ... However, we did not change the labels in the training or test
> data to make these classes identical to preserve any institutional
> preferences or other information in the data.

The Challenge data page (v1.0.2, published 2022-07-29,
<https://physionet.org/content/challenge-2020/1.0.2/>) also warns:

> ... there are bound to be some errors or debatable labels in each database.
> ... Part of the Challenge is to work out how to deal with these issues.

The same page defines CPSC-Extra as:

> unused data (CPSC-Extra Database) from the China Physiological Signal
> Challenge in 2018 (CPSC2018) ... The unused/extra data from the CPSC2018 is
> NOT the test data from the CPSC2018.

Verified facts: labels have heterogeneous provenance; the Challenge preserved
original labels; official equivalence is applied only in scoring.

### 1.3 Peer-reviewed dataset paper

PTB-XL (Wagner et al., *Scientific Data*, 2020,
<https://doi.org/10.1038/s41597-020-0495-6>) describes up to two cardiologist
annotations per record, multiple SCP-ECG statements, and higher-quality folds
9 and 10. This explains why two copies of one signal can carry different
labels: they were separate annotation events, not a single label set.

### 1.4 Independent technical analysis

Ruben Abbou, *Repeated ECGs, unassessed diagnoses and missing patient
identifiers in public ECG datasets* (November 2026),
<https://rubenabbou.com/work/repeated-ecgs-public-datasets>, reports:

> In three other Challenge datasets, it found ECGs published two to four
> times: 505 of the 6,877 ECGs of CPSC 2018, 137 of the 3,453 of its
> supplement, and 186 of the 10,344 of Georgia.

> All 481 pairs inside these datasets are identical sample for sample over
> their full length.

> The two copies of one ECG carried different diagnoses in 33 of the 70 pairs
> of the CPSC 2018 supplement and in 17 of the 38 pairs of PTB-XL.

> ... a search of the Challenge papers and the literature ... found no report
> of the repeated ECGs inside CPSC 2018, its supplement or Georgia, nor of
> the different diagnoses carried by copies of one ECG.

This is an independent, non-peer-reviewed technical analysis; it cites the
PTB-XL changelogs and the Challenge documentation. Its Georgia count
(92 groups / 186 ECGs) matches this audit exactly; its CPSC/PTB-XL counts
are close but differ slightly because it fingerprints the first 10 s rounded
to 10 µV, while this audit uses full-length exact raw int16 SHA-256.

### 1.5 GitHub and forum search

Search date: **2026-12-09**.

A GitHub issue search on the official Challenge repositories
(`evaluation-2020`, `physionetchallenges.github.io`) returned no specific
duplicate/conflicting-label issue. A Google Groups search of
`physionet-challenges` returned no specific thread on CPSC/Georgia duplicate
signals. Absence of public discussion is **not** evidence that the duplicates
are harmless.

CPSC 2018 primary source: Liu et al., *An open access database for evaluating
the algorithms of electrocardiogram rhythm and morphology abnormality
detection* (CPSC 2018), 6,877 12-lead recordings from 11 hospitals, 9 classes,
500 Hz. CPSC-Extra is the unused CPSC 2018 data, per the Challenge page.

## 2. Audit of the 357 conflict groups

- Groups: **357**
- Sources: `cpsc_2018 + cpsc_2018_extra`: 317; `cpsc_2018_extra`: 25; `cpsc_2018`: 1; `ptb-xl`: 14

| Classification | Groups |
|---|---:|
| equivalent_only | 0 |
| compatible_complementary | 196 |
| hierarchical_or_granularity | 160 |
| unclear_or_alternative | 1 |
| potentially_contradictory | 0 |
| unclear_unknown_code | 0 |

- PTB-XL conflict groups: **14**
- PTB-XL groups with an official changelog resolution: **14**
- Non-PTB-XL groups: **343**

Non-PTB-XL triage:

- compatible/complementary: **184**
- hierarchical/granularity: **158**
- alternative: **1**
- strongly contradictory: **0**
- unknown code: **0**

- Groups containing an official-equivalence pair: **44**

The classifications are a **rule-based triage**, not a cardiologist
adjudication. They use only the curated relations in
`label_relations.csv`; all non-official groups still require review.

### 2.1 PTB-XL official consensus

- PTB-XL conflict groups with an official changelog resolution: **14 of 14**

Thirteen have an explicit consensus line in the v1.0.3 changelog. The
fourteenth is the triplicate change 35; the changelog has no consensus
line, so the retained record's labels are the official labels. The
Challenge SNOMED labels still need mapping from the official SCP labels.

### 2.2 Main label differences

The most frequent differing pairs are:

- `RBBB` + `CRBBB` (official equivalent)
- `RBBB` + `IRBBB` (severity/hierarchy)
- `OldMI` + `NSSTTA` (compatible families)
- `OldMI` + `RBBB` (compatible families)
- `VEB` + `PVC` (ventricular ectopy family)
- `LBBB` + `ILBBB` (severity/hierarchy)
- `AF` + `AFAFL` (combined atrial label)

The full pair list and per-group audit are in `conflict_audit.csv`.

## 3. Composite-annotation feasibility

### 3.1 Equivalent-only

The official Challenge equivalence pairs are:

- `CRBBB` ↔ `RBBB`
- `PVC` ↔ `VPB`
- `PAC` ↔ `SVPB`

These can be normalized to the representative code without clinical
ambiguity. No group is equivalent-only, but 44 groups contain an
equivalent pair that can be normalized even when the group also has
other differences. Equivalent normalization is the only reconciliation
that does not require expert review.

### 3.2 Compatible/complementary

When one record adds an independent diagnosis (e.g. `OldMI` + `NSSTTA`,
`OldMI` + `RBBB`), a union is biologically plausible. There are 184
such non-PTB-XL groups. A union changes the label set and must be
reviewed; it is not automatically accepted.

### 3.3 Hierarchical/granularity

Differences such as `Brady`/`SB`, `TAb`/`TInv`, `LBBB`/`ILBBB`,
`RBBB`/`IRBBB`, `MI`/`OldMI`, and `NSR`/`SB`/`STach` reflect severity,
subtype, or coding granularity. There are 158 such non-PTB-XL groups.
A union may be acceptable, but the most specific or a consensus label
should be chosen after review.

### 3.4 Alternative/contradictory

Differences such as `AF`/`AFL`, `NSR`/`AF`, `LBBB`/`RBBB`,
`LAD`/`RAD`, and `Brady`/`STach` are alternative or mutually exclusive
interpretations. They must not be unioned. The curated triage found one
AF/AFL alternative group and zero strong mutual-exclusion groups; this
does not prove the remaining groups are contradiction-free, because the
relation table is not exhaustive. All 343 non-official groups still
require review.

## 4. Recommended policy

1. **PTB-XL:** use the official v1.0.3 consensus labels for the retained
   record, not a union of the Challenge labels. Preserve the original labels
   in provenance. Map the SCP consensus to SNOMED before updating the
   inventory.
2. **Official equivalence only:** normalize `CRBBB`/`RBBB`,
   `PVC`/`VPB`, and `PAC`/`SVPB` to their representative codes.
3. **Compatible/complementary:** propose unions with provenance, but require
   a documented review checklist before training.
4. **Hierarchical/granularity:** expert review; choose the most specific
   label or an approved union.
5. **Alternative/contradictory/unknown:** keep original annotations; exclude
   from training until cardiologist review.
6. **Splitting:** every canonical group must remain on one side of the split
   (`split_group_id`); datasets without patient IDs must be kept whole.

### 4.1 Counts

- High-confidence groups (official PTB-XL resolution or equivalent-only): **14**
- Union candidates after review (non-PTB-XL compatible/complementary): **184**
- Hierarchical/granularity requiring review: **158**
- Alternative/contradictory/unresolved: **1**
- Requiring expert review: **343**
- Groups containing an official-equivalence pair: **44**

## 5. Proposed changes to the canonical inventory

Not implemented.  Proposed additions:

- `reconciliation_status` (official_consensus / equivalent / union_review /
  hierarchical_review / contradictory_review / unresolved)
- `reconciliation_policy` and `candidate_composite`
- `candidate_label_system` (SNOMED-CT or SCP-ECG)
- `manual_review_required` and `reviewer` fields
- `evidence_refs` (PTB-XL changelog, Challenge paper, this audit)

Until approved, keep the current conservative modelling inventory
(41,947 records) unchanged and keep all 357 conflict groups excluded.

## 6. Audit files

- `conflict_audit.csv` / `.parquet` — all 357 groups with classifications,
  evidence, candidate composites and actions
- `label_relations.csv` — curated equivalence/hierarchy/alternative/
  mutually-exclusive relations and rationale
- `ptbxl_official_duplicates.csv` — official PTB-XL drop/keep/consensus rows
- `reconciliation_summary.json` — counts

## 7. Limitations

- The classification is rule-based, not a cardiologist adjudication.
- The curated relations are incomplete; same-family but unlisted pairs are
  treated as compatible and still require review.
- PTB-XL official consensus is in SCP-ECG codes; the SNOMED mapping is pending.
- No official duplicate/consensus policy was found for CPSC/CPSC-Extra/Georgia.
- The independent repeated-ECG analysis is not peer-reviewed and uses a
  slightly different fingerprint (first 10 s, 10 µV rounding).
- Absence of GitHub/forum discussion does not imply the duplicates are benign.
- No original data, annotation, canonical inventory or modelling inventory
  was modified.
