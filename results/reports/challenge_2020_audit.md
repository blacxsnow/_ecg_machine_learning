# PhysioNet Challenge 2020 1.0.2 — Dataset Audit

- Dataset root: `/home/raptor/workspace/sandbox/main-projects/portfolio-projects/_ecg_machine_learning/datasets/challenge-2020-1.0.2`
- Total training records: **43101**
- Total training payload: **8.06 GB** (**7.51 GiB**)
- Public sources: **6**

## 1. Integrity

- SHA-256 manifest entries: **86316**
- Verified: **86316**
- Failed: **0**
- Missing: **0**
- Checksum pass time: 21.8 s

## 2. Source inventory

| Source | Groups | Records | fs (Hz) | Leads | Duration min/median/max (s) | Format | Signal bytes |
|---|---:|---:|---|---:|---|---:|---:|
| cpsc_2018 | 7 | 6877 | 500 | 12 | 6.0 / 12.0 / 144.0 | 16x1+24 | 1.32 GB |
| cpsc_2018_extra | 4 | 3453 | 500 | 12 | 8.0 / 12.0 / 98.0 | 16x1+24 | 0.66 GB |
| georgia | 11 | 10344 | 500 | 12 | 5.0 / 10.0 / 10.0 | 16x1+24 | 1.24 GB |
| ptb | 1 | 516 | 1000 | 12 | 32.0 / 115.2 / 120.0 | 16x1+24 | 1.37 GB |
| ptb-xl | 22 | 21837 | 500 | 12 | 10.0 / 10.0 / 10.0 | 16x1+24 | 2.62 GB |
| st_petersburg_incart | 1 | 74 | 257 | 12 | 1800.0 / 1800.0 / 1800.0 | 16x1+24 | 0.82 GB |

Duration note: the project page describes CPSC records as 6-60 s, but the
released files include longer records (up to 144 s in CPSC 2018 and 98 s in
CPSC 2018 extra). Duration must be read from each header, not assumed.

## 3. Signal validation (sample)

| Source | Record | Shape | Finite | Min | Max | Method |
|---|---|---|---:|---:|---:|---|
| cpsc_2018 | A0001 | 7500x12 | True | -1.197 | 1.296 | wfdb |
| cpsc_2018 | A0002 | 5000x12 | True | -1.244 | 0.853 | wfdb |
| cpsc_2018 | A0003 | 5000x12 | True | -0.981 | 1.487 | wfdb |
| cpsc_2018 | A0004 | 5974x12 | True | -2.459 | 4.276 | wfdb |
| cpsc_2018 | A0005 | 12500x12 | True | -1.769 | 1.633 | wfdb |
| cpsc_2018_extra | Q0001 | 5000x12 | True | -1.985 | 0.946 | wfdb |
| cpsc_2018_extra | Q0002 | 7500x12 | True | -2.178 | 2.395 | wfdb |
| cpsc_2018_extra | Q0003 | 6000x12 | True | -1.134 | 1.152 | wfdb |
| cpsc_2018_extra | Q0004 | 5000x12 | True | -1.058 | 2.405 | wfdb |
| cpsc_2018_extra | Q0005 | 23853x12 | True | -2.378 | 2.113 | wfdb |
| georgia | E00001 | 5000x12 | True | -0.81 | 1.137 | wfdb |
| georgia | E00002 | 5000x12 | True | -0.834 | 1.171 | wfdb |
| georgia | E00003 | 5000x12 | True | -0.705 | 2.527 | wfdb |
| georgia | E00004 | 5000x12 | True | -2.147 | 2.459 | wfdb |
| georgia | E00005 | 5000x12 | True | -0.536 | 1.083 | wfdb |
| ptb | S0001 | 38400x12 | True | -0.955 | 1.812 | wfdb |
| ptb | S0002 | 115200x12 | True | -2.652 | 3.439 | wfdb |
| ptb | S0003 | 115200x12 | True | -2.019 | 2.924 | wfdb |
| ptb | S0004 | 115200x12 | True | -3.779 | 2.496 | wfdb |
| ptb | S0005 | 115200x12 | True | -1.19 | 2.403 | wfdb |
| ptb-xl | HR00001 | 5000x12 | True | -1.444 | 0.69 | wfdb |
| ptb-xl | HR00002 | 5000x12 | True | -3.335 | 2.356 | wfdb |
| ptb-xl | HR00003 | 5000x12 | True | -1.14 | 1.204 | wfdb |
| ptb-xl | HR00004 | 5000x12 | True | -2.765 | 3.025 | wfdb |
| ptb-xl | HR00005 | 5000x12 | True | -2.047 | 1.732 | wfdb |
| st_petersburg_incart | I0001 | 462600x12 | True | -11.735 | 11.735 | wfdb |
| st_petersburg_incart | I0002 | 462600x12 | False | -14.65 | 32.767 | wfdb |
| st_petersburg_incart | I0003 | 462600x12 | True | -31.476 | 31.476 | wfdb |
| st_petersburg_incart | I0004 | 462600x12 | True | -15.696 | 15.696 | wfdb |
| st_petersburg_incart | I0005 | 462600x12 | True | -3.269 | 3.269 | wfdb |

## 3b. Data-quality findings

- INCART records with non-finite samples: **2** records, **2** record-lead rows.

| Record | Lead | Samples | Non-finite | First bad |
|---|---|---:|---:|---:|
| I0002 | V6 | 462600 | 172079 | 0 |
| I0069 | V4 | 462600 | 295384 | 150101 |

These are source-data defects, not reader failures. The affected leads
contain NaN values and must be masked or excluded before signal analysis.

## 4. Overlap with existing datasets

### PTB-XL

- Challenge `ptb-xl`: **21837** records
- Existing `ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3`: **21799** records
- Exact raw-int16 signal matches: **21799** unique hashes
- Challenge records matched: **21835**
- Existing records matched: **21799**
- Challenge-only hashes: 2
- Challenge-only records: **2**
- Duplicate signal groups: **34** (**36** extra records)
- Existing-only hashes: 0

Challenge-only records:

- `HR03832`
- `HR11838`

Duplicate signal groups:

- `HR00462,HR13802`
- `HR13799,HR13800`
- `HR07777,HR07778`
- `HR02511,HR07784`
- `HR01371,HR13796`
- `HR00143,HR00144`
- `HR00456,HR00457`
- `HR00139,HR07781`
- `HR05817,HR09824`
- `HR00142,HR13803`
- `HR11810,HR15741`
- `HR00459,HR00460`
- `HR00145,HR00463`
- `HR07779,HR07780`
- `HR13797,HR13798`
- `HR11814,HR11815,HR11816`
- `HR00140,HR01370`
- `HR00146,HR11817`
- `HR00458,HR03797`
- `HR00141,HR02509`
- `HR03795,HR03796`
- `HR00461,HR09823`
- `HR13793,HR13794`
- `HR13791,HR13792`
- `HR07782,HR07783`
- `HR09825,HR11813`
- `HR03798,HR03799`
- `HR11809,HR15742`
- `HR00137,HR00138`
- `HR18150,HR18151`
- `HR09821,HR09822`
- `HR03800,HR03801,HR03802`
- `HR09888,HR09889`
- `HR02506,HR02507`

Interpretation: the challenge PTB-XL signal set is effectively the existing
PTB-XL 1.0.3 set (all 21,799 records match exactly) plus two unique records
and 36 exact duplicate records. It is not an independent cohort.

### PTB Diagnostic ECG Database

- Challenge `ptb`: **516** records
- Existing `ptb-diagnostic-ecg-database-1.0.0`: **549** records
- Challenge sampling rates: [1000.0]
- Existing sampling rates: [1000.0]
- Challenge lead counts: [12]
- Existing lead counts: [15]
- Challenge gains: ['1000.0']
- Existing gains: ['2000.0']

Challenge PTB sample-count distribution:

| Samples | Duration (s) | Records |
|---:|---:|---:|
| 32000 | 32.0 | 3 |
| 38400 | 38.4 | 32 |
| 76800 | 76.8 | 1 |
| 87910 | 87.9 | 1 |
| 91987 | 92.0 | 1 |
| 96588 | 96.6 | 1 |
| 97000 | 97.0 | 1 |
| 115174 | 115.2 | 3 |
| 115200 | 115.2 | 359 |
| 118184 | 118.2 | 1 |
| 120012 | 120.0 | 113 |

Source-level comparison. Challenge PTB uses renumbered IDs, 12 of the original 15 leads, gain 1000 instead of 2000, and variable-length recordings (mostly 115.2 s or 120.012 s; only 32 records are 38.4 s), so byte-level identity is not expected.

## 5. Additional sources

The public release also contains CPSC 2018, CPSC 2018 extra, Georgia, and
St Petersburg INCART. These are not present in the existing PTB/PTB-XL
directories and should be treated as new, non-overlapping sources.

## 6. Test partition

The public 1.0.2 archive contains `training/` only. No hidden challenge
test partition or test labels are included. Any claim about the withheld
test set cannot be audited from this download.

## 7. Recommendation

- Keep `challenge-2020-1.0.2` in its own namespace; do not pool it with
  PTB-XL or PTB until the overlapping `ptb-xl` and `ptb` sources are
  deduplicated.
- Use the additional sources (CPSC 2018, CPSC 2018 extra, Georgia,
  INCART) only after checking their own label mappings.
- The challenge `.mat` files are MATLAB-v4 wrappers with a 24-byte header;
  WFDB reads them through the `16x1+24` offset.

## 8. Outputs

- `source_summary.csv`
- `group_summary.csv`
- `record_inventory.csv`
- `checksum_failures.csv`
- `signal_validation.csv`
- `overlap_ptbxl_matches.csv`
- `ptbxl_duplicates.csv`
- `ptbxl_challenge_only.csv`
- `incart_nonfinite.csv`
- `overlap_summary.json`
- `records_per_source.png`
