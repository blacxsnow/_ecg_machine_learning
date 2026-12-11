# Dataset Relationships

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]]

## Duplicate packaging

These archives duplicate an extracted directory. Eight were already extracted; PTBDB was extracted after the initial audit. No archive was re-extracted:

| Archive | Extracted counterpart | Relationship |
|---|---|---|
| `brugada-huca-2.0.0.zip` | `brugada-huca-12-lead-...-2.0.0/` | same version; 363 headers in both |
| `edb-1.0.0.zip` | `european-st-t-database-1.0.0/` | same 90-record EDB package |
| `ltdb-1.0.0.zip` | `mit-bih-long-term-ecg-database-1.0.0/` | same 7-record package |
| `ludb-1.0.1.zip` | `lobachevsky-university-electrocardiography-database-1.0.1/` | same 200-record package |
| `mitdb-1.0.0.zip` | `mit-bih-arrhythmia-database-1.0.0/` | same package; includes 48 primary + 23 `x_mitdb` records |
| `noise-holter-database-1.0.0.zip` | `noise-holter-database-...-1.0.0/` | same incomplete 6,130-file package |
| `ptb-xl-1.0.3.zip` | `ptb-xl-a-large-publicly-available-...-1.0.3/` | same 21,799-record package |
| `ptb-xl-plus-1.0.1.zip` | `ptb-xl-a-comprehensive-...-1.0.1/` | same derived feature package |
| `ptbdb-1.0.0.zip` | `ptb-diagnostic-ecg-database-1.0.0/` | same 549-record package; extracted after the initial audit |

All nine archives now duplicate an extracted directory. The archives remain the
preserved originals; no duplicate extraction was performed for the eight
datasets that were already extracted.

## Derived and paired data

- **PTB-XL+ 1.0.1 is derived from PTB-XL 1.0.3.** Its 21,799 feature rows are not additional independent ECGs. Median beats, fiducial points and features inherit PTB-XL record identities.
- **PTB-XL 100 Hz and 500 Hz are paired representations of the same 21,799 records.** They are not independent cohorts and must not both enter a population PCA as separate samples.
- **PTB-XL and PTBDB** are both Physikalisch-Technische Bundesanstalt (PTB) resources. The exact patient overlap cannot be verified from local files. Treat them as potentially related, not as independent cohorts, until cross-record identity is checked.
- **MIT-BIH Arrhythmia (MITDB) and MIT-BIH Long-Term (LTDB)** share the MIT-BIH institutional lineage but contain different record sets. The local package does not provide a cross-database patient map.
- **Noise Holter** contains 6,130 segments nested under 310 subject prefixes. Segments from the same prefix are repeated observations, not independent patients. The README's 258-subject claim does not match the local prefix count.

## Independence rule

For any PCA or statistical comparison, group by `patient_id` / subject prefix, not by record or segment count. PTB-XL+ is a projection of PTB-XL, not a new cohort.
