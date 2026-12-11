# Additional ECG Dataset Audit: LUDB, Brugada-HUCA, Chapman-Shaoxing/Ningbo

Generated: 2026-12-09T20:02:31.703495+00:00

This is an additive audit. It does not modify original datasets,
Challenge deduplication/reconciliation artifacts, the modelling inventory,
or any labels. No model training was performed.

## 1. Executive summary

Three additional 12-lead datasets were audited. **LUDB** is the best
small external-validation candidate for the 500 Hz, 10 s pipeline.
**Brugada-HUCA** is a specialized single-condition cohort and should not be
used as general 27-class training data. **Chapman-Shaoxing/Ningbo** is the
largest additional cohort (45,152 records) and is technically compatible
with 500 Hz, 12-lead, 10 s preprocessing, but its diagnostic vocabulary
requires mapping and it should be treated as an external/large auxiliary
cohort rather than a drop-in replacement for the Challenge labels.

## 2. Acquisition and storage

| Dataset | Version | Records | Local path | Status |
|---|---|---:|---|---|
| LUDB | 1.0.1 | 200 | `datasets/lobachevsky-university-electrocardiography-database-1.0.1` | already present; checksum verified |
| Brugada-HUCA | 2.0.0 | 363 | `datasets/brugada-huca-12-lead-ecg-recordings-for-the-study-of-brugada-syndrome-2.0.0` | already present; checksum verified |
| Chapman-Shaoxing/Ningbo | 1.0.0 | 45152 nominal / 45151 readable | `datasets/ecg-arrhythmia-1.0.0/a-large-scale-12-lead-electrocardiogram-database-for-arrhythmia-study-1.0.0` | downloaded from PhysioNet ecg-arrhythmia 1.0.0 |

Chapman-Shaoxing/Ningbo is distributed as the combined PhysioNet
`ecg-arrhythmia` 1.0.0 release: 45,152 records, 2.3 GB zipped, 5.1 GB
uncompressed. LUDB is 34 MB; Brugada-HUCA is 13 MB.

## 3. LUDB 1.0.1

- Records/patients: **200/200**.
- Signal: 12 leads, 500 Hz, 10 s, manually delineated P/QRS/T boundaries.
- Labels: human cardiologist diagnostic categories (rhythm, axis,
  conduction, ectopy, hypertrophy, pacing, ischemia, repolarization, other).
- Annotation provenance: manual annotation by doctors in Nizhny Novgorod.
- Compatibility: direct 500 Hz/10 s/12-lead; small volume.
- Role: external validation or secondary fine-tuning after label mapping.

## 4. Brugada-HUCA 2.0.0

- Records/patients: **363/363**.
- Signal: 12 leads, 100 Hz, 12 s, WFDB; distributed files are byte-identical
  to the 1.0.0 waveforms per the release notes.
- Labels: Brugada diagnosis, any basal pattern, basal pattern code,
  sudden-death indicator. Every record has metadata; 200 records have no
  positive flag, which means negative for the listed binary labels, not
  missing annotation.
- Annotation provenance: diagnosis labels verified against the clinical
  source; no per-record annotator flag is supplied.
- Compatibility: needs 100→500 Hz resampling; single-condition labels.
- Role: specialized Brugada validation only.

## 5. Chapman-Shaoxing/Ningbo (PhysioNet ecg-arrhythmia 1.0.0)

- Records: **45151 readable / 45152 nominal**.
- Corrupted/unreadable headers: **1** (`JS01052`).
- Sampling/leads: **{500.0: 45151}**, **{12: 45151}**.
- Duration: 10.0-10.0 s; median 10.0 s.
- Label classes observed: **94**.
- Label generation: licensed physician labels rhythm and other conditions;
  a second licensed physician validates; a senior physician adjudicates
  disagreements. This is a strong human-annotation provenance statement.
- Labels are applied to the entire 10 s recording, not to specific beats.
- Signal: 500 Hz, 12 leads, 10 s, WFDB; 45,152 patients.
- Compatibility: direct 500 Hz/12-lead/10 s. Label vocabulary and SNOMED
  mapping require review before supervised use.
- Role: large external/auxiliary cohort; not a drop-in 27-class replacement.

## 6. Label vocabulary

Class counts are in `label_vocabulary.csv`. LUDB uses human-readable
diagnostic categories; Brugada-HUCA uses Brugada-specific labels;
Chapman-Shaoxing/Ningbo uses physician-assigned rhythm/condition labels
with a SNOMED-CT mapping table (`ConditionNames_SNOMED-CT.csv`).
It contains 94 observed SNOMED codes; 43 do not have a full-name mapping
in the supplied condition table. Those codes are preserved and listed in
`unmapped_label_names.csv`. Coverage of the official Challenge scored
classes is in `challenge_class_coverage.csv`. All 27 Challenge scored
classes are present, but prevalence is very uneven: sinus bradycardia
36.7%, sinus rhythm 18.0%, atrial flutter 17.9%, sinus tachycardia 16.1%,
and T-wave abnormal 15.6% are dominant, while bradycardia and SVPB are
rare. Do not assume these labels are equivalent to the Challenge 27 classes.

## 7. Signal quality

| Dataset | Sampled | Unreadable | Severely limited | Noisy | Usable |
|---|---:|---:|---:|---:|---:|
| LUDB | 200 | 0 | 3 | 0 | 197 |
| Brugada-HUCA | 250 | 0 | 0 | 218 | 32 |
| Chapman-Shaoxing/Ningbo | 250 | 0 | 12 | 4 | 234 |

The quality metrics are heuristic technical indicators (non-finite,
flatline, saturation, extreme amplitude, high-frequency noise). They do
not establish clinical readability and do not justify automatic exclusion.

## 8. Duplicates

Within-dataset exact-signal hashes are in `within_dataset_duplicates.csv`.
LUDB and Brugada-HUCA were fully hashed. Chapman-Shaoxing/Ningbo was not
fully signal-hashed in this pass because of its size; a file-level SHA-256
duplicate pass found 87 duplicate groups / 87 extra records.
Across all three additional datasets, 43 duplicate groups
have differing annotation sets. Examples include AF vs AFL, VPB vs PVC,
RBBB vs CRBBB, and complementary T-wave/ST-T labels. These are not unioned
or resolved here. The one malformed header is listed in
`ecg_arrhythmia_corrupted_records.csv`.

## 9. Compatibility with the project pipeline

| Dataset | 12-lead | 500 Hz | ~10 s | Label mapping | Recommended role |
|---|---|---|---|---|---|
| LUDB | yes | yes | yes | partial manual | external validation / secondary |
| Brugada-HUCA | yes | no (100 Hz) | 12 s | none for 27-class | specialized validation |
| Chapman-Shaoxing/Ningbo | yes | yes | yes | partial SNOMED | large external/auxiliary |

## 10. Recommendations

1. Use LUDB as the first additional 12-lead external-validation dataset.
2. Keep Brugada-HUCA separate from general training; use it only for
   Brugada-specific validation or representation learning.
3. Review Chapman-Shaoxing/Ningbo class mappings before any supervised use.
4. Do not pool these datasets into the Challenge 27-class head without an
   explicit label mapping and source-held-out evaluation.
5. Run duplicate and patient-leakage checks for Chapman-Shaoxing/Ningbo
   before training.
6. Preserve all original labels; do not automatically union or relabel.

## 11. Decisions requiring approval

- Whether LUDB is accepted as an external-validation cohort.
- Whether Brugada-HUCA is retained only as a specialized validation cohort.
- Whether Chapman-Shaoxing/Ningbo is accepted as a large auxiliary cohort
  after label mapping and duplicate review.
- Which source-held-out evaluation protocol will be used for these datasets.

## Artifacts

- `results/tables/additional_ecg_datasets_audit/`
- `results/figures/additional_ecg_datasets_audit/`
- `results/reports/additional_ecg_datasets_audit.md`

