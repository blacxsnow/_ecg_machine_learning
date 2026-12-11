# PhysioNet / Computing in Cardiology Challenge 2020 — Reference

- **Project page:** <https://physionet.org/content/challenge-2020/1.0.2/>
- **Challenge site:** <https://physionetchallenges.github.io/2020/>
- **Version:** 1.0.2 (published 2022-07-29)
- **DOI:** [10.13026/dvyd-kd57](https://doi.org/10.13026/dvyd-kd57)
- **License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
- **Scoring code:** <https://github.com/physionetchallenges/evaluation-2020>
- **Local scoring clone:** `third_party/evaluation-2020` (commit `8ad0242`)
- **Local data target:** `datasets/challenge-2020-1.0.2/`

## Citation

Perez Alday, E. A., Gu, A., Shah, A., Liu, C., Sharma, A., Seyedi, S.,
Bahrami Rad, A., Reyna, M., & Clifford, G. (2022).
*Classification of 12-lead ECGs: The PhysioNet/Computing in Cardiology
Challenge 2020* (version 1.0.2). PhysioNet. RRID:SCR_007345.
<https://doi.org/10.13026/dvyd-kd57>

Original publication:
Perez Alday EA, Gu A, Shah AJ, Robichaux C, Wong AI, Liu C, Liu F, Rad AB,
Elola A, Seyedi S, Li Q, Sharma A, Clifford GD, Reyna MA.
*Classification of 12-lead ECGs: the PhysioNet/Computing in Cardiology
Challenge 2020.* Physiological Measurement, 2020.
<https://doi.org/10.1088/1361-6579/abc960>

## Task

Given one 12-lead ECG recording, identify one or more clinical diagnoses from
a controlled SNOMED-CT label set, and provide a probability/confidence for each
diagnosis. The hidden test set determined the final ranking.

Example output for one recording (three lines: class IDs, binary outputs,
probabilities):

```text
164889003, 270492004, 164909002, 426783006, 59118001, 284470004, 164884008, 429622005, 164931005
  1,       1,         0,         0,         0,        0,          0,          0,         0
0.9,       0.6,       0.2,       0.05,      0.2,      0.35,       0.35,       0.1,       0.1
```

## Training sources (public 1.0.2 release)

The public release contains **six training sources**. It does **not** contain
the hidden challenge test set.

| Source directory | Records | Sampling | Duration | Notes |
|---|---:|---|---|---|
| `cpsc_2018` | 6,877 | 500 Hz | 6–60 s | CPSC 2018 public data |
| `cpsc_2018_extra` | 3,453 | 500 Hz | 6–60 s | unused CPSC 2018 data |
| `st_petersburg_incart` | 74 | 257 Hz | 30 min | INCART 12-lead arrhythmia DB |
| `ptb` | 516 | 1000 Hz | — | PTB Diagnostic ECG Database |
| `ptb-xl` | 21,837 | 500 Hz | 10 s | PTB-XL 1.0.1-era release |
| `georgia` | 10,344 | 500 Hz | 10 s | Georgia 12-lead ECG Challenge DB |
| **Total** | **43,101** | | | |

A fifth source, an **undisclosed American database** of 10,000 ECGs, was
retained entirely as test data and is **not** in the public release. The
Challenge organisers state that the test data will not be released, including
after the Challenge.

The local `ptb` and `ptb-xl` directories overlap conceptually with the existing
`datasets/ptb-diagnostic-ecg-database-1.0.0` and
`datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3`
copies. They must not be pooled without deduplication.

## Data format

Each record consists of:

- a WFDB header `*.hea`;
- a binary MATLAB v4 `*.mat` file containing the signal variable `val`.

Header example (from the project page; note that the actual released files use
spaces after `#` — see the scoring analysis):

```text
A0001 12 500 7500
A0001.mat 16+24 1000/mV 16 0 28 -1716 0 I
...
#Age: 74
#Sex: Male
#Dx: 426783006
#Rx: Unknown
#Hx: Unknown
#Sx: Unknown
```

- First line: record ID, number of leads, sampling frequency, number of samples.
- Signal lines: file, format/offset, gain(baseline)/units, ADC resolution,
  ADC zero, initial value, checksum, block size, lead name.
- Comments: age, sex, diagnosis (`Dx`), prescription (`Rx`), history (`Hx`),
  symptom/surgery (`Sx`).
- The `.mat` files are MATLAB v4 wrappers; the signal payload starts after a
  24-byte header, which is why the WFDB format field is `16+24`.
- Labels are SNOMED-CT codes in the `Dx` comment.
- Scored/unscored label mappings and the 27×27 weight matrix are in the
  evaluation repository.

## Evaluation

The Challenge uses a weighted, normalized multi-class multi-label confusion
metric that gives partial credit to clinically similar misdiagnoses.

- True positives receive full credit.
- False negatives receive partial credit according to the weight matrix.
- False positives receive no credit (or reduce credit).
- The score is normalized so that an always-correct classifier scores 1 and an
  always-normal classifier scores 0.

The reference implementation also reports AUROC, AUPRC, accuracy, macro
F-measure, F-beta (β = 2), and G-beta. The final ranking uses the Challenge
metric.

See `docs/references/evaluation-2020-analysis.md` for the implementation
analysis, formulas, and practical caveats.

## Download

Official options:

```bash
# ZIP (4.5 GB compressed, 7.5 GB uncompressed)
# https://physionet.org/content/challenge-2020/get-zip/1.0.2/

# PhysioNet Python package
physionet download challenge-2020 --version 1.0.2

# Recursive terminal download
wget -r -N -c -np https://physionet.org/files/challenge-2020/1.0.2/
```

**AWS mirror:** the `physionet` package checks
`https://physionet-open.s3.amazonaws.com/challenge-2020/1.0.2/SHA256SUMS.txt`.
As of this audit that path returns **404**; the open S3 bucket has
`challenge-2019` and `challenge-2022` but **not** `challenge-2020`. Therefore
`--source aws` is not a usable route for this project, despite the package
reporting the mirror as reachable.

**Observed throughput:** the Challenge 2020 endpoints were throttled to roughly
120–190 KiB/s per IP from this environment (16 connections did not materially
help), whereas the PTB-XL ZIP reached ~1.8 MB/s. The download is therefore
slow but resumable.

Local download state at the time of writing:

- ZIP: `datasets/challenge-2020-1.0.2.zip`
- Partial aria2c control file: `datasets/challenge-2020-1.0.2.zip.aria2`
- Checksums: `SHA256SUMS.txt` contains 86,316 entries.

## Integrity and audit

The audit pipeline is `experiments/09_audit_challenge_2020.py`. It:

- inventories all six training sources and groups;
- parses every `.hea` header;
- verifies the SHA-256 manifest;
- validates sample signals with WFDB / `scipy.io.loadmat`;
- quantifies exact PTB-XL signal overlap against the existing 1.0.3 copy;
- documents the PTB source-level overlap and format differences;
- writes `results/tables/challenge_2020_audit/` and
  `results/reports/challenge_2020_audit.md`.

## Caveats

- The public release is training data only; the hidden test data is unavailable.
- The `ptb` and `ptb-xl` subsets are derived from databases already present in
  this project; they are not independent new cohorts.
- The `ptb-xl` subset is a 1.0.1-era release (21,837 records), while the local
  copy is 1.0.3 (21,799 records); exact overlap must be measured, not assumed.
- The `ptb` subset uses 516 records, while the local PTB Diagnostic database has
  549 headers; again, overlap must be measured.
- Label quality varies by source; the Challenge organisers explicitly warn about
  label errors and debatable diagnoses.
- The actual released headers and the reference scorer disagree on `#Dx`
  spacing; see the scoring analysis.
