# ECG Dataset Observatory Report

**Status:** draft audit for research planning  
**Audit date:** 2026-12-09  
**Scope:** local datasets only; no downloads, resampling, filtering, PCA or scientific inference  
**Vault:** `results/dataset_observatory/`

## 1. Executive summary

Nine dataset resources are present locally: all nine are now extracted. Nine
archives duplicate extracted directories. Eight were already extracted; PTBDB
was extracted after the initial audit. The reports below reflect the extracted
state. No raw dataset was modified, and no archive was re-extracted.

The strongest resource for standard 12-lead analysis is **PTB-XL 1.0.3**:
21,799 ten-second records from 18,869 patients, 12 leads, paired 100 Hz and
500 Hz, extensive SCP labels and stratified folds. It is the recommended
initial PCA cohort.

**PTB-XL+ 1.0.1 is derived from PTB-XL 1.0.3** and is not an independent
dataset. **PTBDB 1.0.0** is a separate extracted PTB resource with 549
12-second records from 290 patient directories, 12 conventional leads plus
3 Frank leads at 1000 Hz; it is suitable for external/robustness work.
**LUDB 1.0.1** (200 subjects, 12 leads, 500 Hz, 10 s) and **Brugada-HUCA 2.0.0**
(363 subjects, 12 leads, 100 Hz, 12 s) are useful 12-lead additions for
out-of-cohort checks. MITDB, LTDB, EDB and Noise Holter are low-channel
datasets and are not standard 12-lead PCA cohorts.

One packaging defect is material: the Noise Holter package lists 6,255 records
but contains 6,130, with subjects 234–239 absent and subject 233 partial. Its
README also claims 258 subjects and 200/256 Hz, while local files contain 310
prefixes and only 200 Hz. Do not use it as a complete cohort until the package
is verified.

## 2. Inventory and extraction status

| Dataset | Version | Access | Records | Patients/subjects | Channels | FS (Hz) | Duration |
|---|---|---|---|---:|---:|---|---|
| PTB-XL | 1.0.3 | extracted | 21,799 | 18,869 | 12 | 100/500 | 10 s |
| PTB-XL+ | 1.0.1 | extracted, derived | 21,799 feature rows | inherited | 12 median-beat leads | 500 (median beats) | 1.2 s median beats |
| PTB Diagnostic ECG | 1.0.0 | extracted | 549 | 290 dirs | 15 (12 + VX/VY/VZ) | 1000 | 12 s |
| MIT-BIH Arrhythmia | 1.0.0 | extracted | 48 primary + 23 x | not encoded | 2 | 360 | ~30 min |
| MIT-BIH Long-Term | 1.0.0 | extracted | 7 | not encoded | 2–3 | 128 | 13.9–23.9 h |
| European ST-T | 1.0.0 | extracted | 90 | 79 subjects | 2 | 250 | 2 h |
| LUDB | 1.0.1 | extracted | 200 | 200 | 12 | 500 | 10 s |
| Brugada-HUCA | 2.0.0 | extracted | 363 | 363 | 12 | 100 | 12 s |
| Noise Holter | 1.0.0 | extracted, incomplete | 6,255 listed / 6,130 actual | 258 claimed / 310 prefixes | 1–2 | 200 actual | 4–349 s |

Full details and individual reports are in [[datasets/]].

## 3. Metadata audit

### PTB-XL 1.0.3

- 21,799 records, 18,869 unique patient IDs, 21,799 headers at each sampling rate.
- Leads: I, II, III, AVR, AVL, AVF, V1–V6; mV; gain 1000; baseline 0; 16-bit.
- 10 seconds per record; 100 Hz (1,000 samples) and 500 Hz (5,000 samples).
- Standard stratified folds 1–10: 2,173–2,198 records per fold.
- Metadata: age, sex, height, weight, device, site, report, SCP codes, human
  validation, noise indicators (`baseline_drift`, `static_noise`,
  `burst_noise`, `electrodes_problems`), pacemaker, fold and WFDB paths.
- 71 SCP statement codes; 16,056 records human-validated, 5,743 not.
- Top statement codes include SR (16,748), NORM (9,514), ABQRS (3,327),
  IMI (2,676), ASMI (2,357), LVH (2,132), NDT (1,825), LAFB (1,623),
  AFIB (1,514), PVC (1,143).

### PTB-XL+ 1.0.1

- Derived from PTB-XL 1.0.3; 21,799 feature rows; no independent raw signals.
- 12SL features: 21,799 rows, 783 columns (schema head).
- ECGdeli features: 21,799 rows, 532 columns.
- UNIG features: 21,795 rows, 749 columns (4 fewer).
- Feature description: 195 rows; labels: 21,799 rows each for 12SL/PTB-XL statements.
- Median beats: 20,914 12SL, 21,794 UNIG; fiducial points: 283,332 `.atr` files.
- Median-beat WFDB headers declare mV, but sampled physical values ranged about
  -1361 to 602 mV, which is not physiologically credible. Validate units before
  using median-beat waveform values for PCA.

### PTB Diagnostic ECG Database 1.0.0

- Archive contains 549 headers, 549 `.dat` and 549 `.xyz` members; 290 patient
  directories; up to five follow-up ECGs per subject.
- 15 signals: i, ii, iii, avr, avl, avf, v1–v6, vx, vy, vz.
- 1000 Hz, 12,000 samples (12 s); 16-bit; 0.5 µV/LSB; representative gain 2000.
- Header comments include age, sex, diagnosis, history, medications and
  interventions; no structured CSV.
- Extracted tree contains all 549 headers, 549 `.dat` and 549 `.xyz` files;
  no `.atr` annotations are included.
- Diagnoses from README: myocardial infarction 148, cardiomyopathy/heart failure
  18, bundle branch block 15, dysrhythmia 14, hypertrophy 7, valvular disease 6,
  myocarditis 4, miscellaneous 5, healthy controls 54.

### MIT-BIH Arrhythmia 1.0.0

- 48 primary records + 23 `x_mitdb` auxiliary records; 71 headers total.
- 2 channels; mostly MLII + V1; some MLII/V5, V5/V2, MLII/V2, V5/MLII.
- 360 Hz, about 30 min (1,805.6 s); mV; gain 200; baseline 1024; 11-bit.
- Beat-by-beat WFDB annotations; 48 primary `.atr` plus an extra `102-0.atr`;
  23 `x_mitdb` annotations. No structured demographic table.

### MIT-BIH Long-Term 1.0.0

- 7 records; 2 channels (one record has 3); generic ECG1/ECG2/ECG3 names.
- 128 Hz; 50,160–85,920 s (13.9–23.9 h); mV; gain 200; baseline 0;
  12-bit (one record 10-bit).
- WFDB annotations for all 7 records. Limited header demographics.

### European ST-T 1.0.0

- 90 two-hour ambulatory excerpts from 79 subjects; 2 leads with variable pairs.
- 250 Hz; 7,200 s; 200 ADC units/mV; 12-bit; baseline 0.
- Beat-by-beat and ST/T annotations: 802,866 annotations; 367 ST episodes and
  401 T-wave episodes. Header comments include age, sex, medications and findings.

### LUDB 1.0.1

- 200 records from 200 subjects; 12 standard leads; 500 Hz; 10 s.
- Per-lead gains vary (about 484–3980); baseline near 0; `adc_res` is reported
  as 0 and must not be read as a zero-bit signal.
- 2,400 per-lead annotation files (`.i`, `.ii`, ..., `.v6`), not aggregate `.atr`.
- 58,429 annotated waves: 21,966 QRS, 19,666 T, 16,797 P.
- Metadata: 200 rows; 85 women, 115 men; age 11–90; rhythm, axis, conduction,
  extrasystole, hypertrophy, pacing and ischemia categories.
- DOI recorded locally: 10.1109/ACCESS.2020.3029211.

### Brugada-HUCA 2.0.0

- 363 subjects, one 12-lead 12-second record each; 100 Hz; 1,200 samples.
- Leads I, II, III, aVR, aVL, aVF, V1–V6; mV; gain 1000; 16-bit; baseline 0.
- Labels: Brugada-positive 162, negative 201; basal pattern 0/1/2 = 329/27/7;
  sudden death 11/352.
- No waveform beat annotations; no age/sex in metadata.

### Noise Holter 1.0.0

- README: 258 two-lead recordings, 6,255 segments, approximately 35 h, 200/256 Hz,
  quality labels Clean/N1/N2 plus noise type and clinical events.
- Actual local package: 6,130 headers, `.dat`, `.atr`, `.qrs`; 310 subject
  prefixes; 6,130 quality annotations; only 200 Hz.
- 125 listed segments are absent. Subjects 234–239 are entirely absent;
  subject 233 is partial.
- 3,641 two-lead segments; 2,489 one-lead segments; durations 4–349 s;
  per-record gain and baseline vary widely.
- Header comments encode `CLASS`, `NOISE` and `EVENTS`; `.atr` files carry
  clinical beat annotations. No structured demographics.

## 4. Signal audit

Representative records were read with WFDB; headers were checked for channel
count, sampling frequency, units, gain, baseline and resolution. In all sampled
extracted records, physical signals were finite, and direct digital-to-physical
reconstruction from header gain/baseline matched `p_signal` exactly.

| Dataset             | Sample audit        | Outcome                                                              |
| ------------------- | ------------------- | -------------------------------------------------------------------- |
| PTB-XL 100 Hz       | record 1            | 12 leads, 1000 samples, 10 s, mV, calibration exact                  |
| PTB-XL 500 Hz       | record 1            | 12 leads, 5000 samples, 10 s, mV, calibration exact                  |
| PTB-XL+ median beat | first UNIG record   | 12 leads, 600 samples, 1.2 s; declared mV but implausible amplitudes |
| PTBDB               | patient095/s0417lre | 15 leads, 12000 samples, 12 s, mV, calibration exact                 |
| MITDB               | record 100          | 2 leads, 360 Hz, finite, calibration exact                           |
| LTDB                | record 14046        | 2 leads, 128 Hz, finite, calibration exact                           |
| EDB                 | e0103               | 2 leads, 250 Hz, finite, calibration exact                           |
| LUDB                | record 1            | 12 leads, 500 Hz, 5000 samples, finite, calibration exact            |
| Brugada             | first record        | 12 leads, 100 Hz, 1200 samples, finite, calibration exact            |
| Noise Holter        | 001-001             | 2 leads, 200 Hz, 5000 samples, finite, calibration exact             |

Limitations:

- PTB-XL+ median-beat physical amplitude needs independent unit validation.
- LUDB `adc_res=0` is a metadata absence, not a bit-depth.
- Noise Holter gain/baseline values vary by device and segment; per-record
  calibration must be used.
- LTDB generic lead names cannot be mapped to standard limb/chest leads without
  additional documentation.
- EDB lead pairs vary by record; cross-record lead alignment is not guaranteed.

## 5. Research suitability matrix

Status: **E** Eligible, **CE** Conditionally eligible, **NE** Not eligible,
**II** Insufficient information.

| Dataset | 12-lead | Multichannel | Per-record PCA | Population PCA | Cross-dataset | Reconstruction |
|---|---|---|---|---|---|---|
| PTB-XL 1.0.3 | E | E | E | E | CE | E |
| PTB-XL+ 1.0.1 | CE | CE | CE | NE (derived/not independent) | CE | CE |
| PTBDB 1.0.0 | E | E | E | CE | CE | E |
| MITDB 1.0.0 | NE | CE (2) | NE | NE | NE | CE (2) |
| LTDB 1.0.0 | NE | CE (2–3) | NE | NE | NE | CE |
| EDB 1.0.0 | NE | CE (2) | NE | NE | NE | CE |
| LUDB 1.0.1 | E | E | E | CE (small n) | CE | E |
| Brugada-HUCA 2.0.0 | E | E | E | CE (selected cohort) | CE | E |
| Noise Holter 1.0.0 | NE | CE (1–2) | NE | NE | NE | CE (noise) |

### Justification summary

- **PTB-XL 1.0.3** is the only large, general-purpose, standard 12-lead,
  dual-rate cohort with patient IDs, labels and folds. It is eligible for all
  primary PCA uses.
- **PTBDB** is standard 12-lead and has 15 channels including Frank leads, but
  is older, 1000 Hz, and likely institutionally related to PTB-XL.
  Use it as external/robustness evidence, not an independent primary cohort.
- **LUDB** is a strong 12-lead 500 Hz cohort with detailed per-lead boundaries,
  but only 200 subjects and 10 s records.
- **Brugada-HUCA** is a clean 12-lead 100 Hz cohort, but selected for Brugada
  evaluation and lacks waveform annotations/demographics.
- **PTB-XL+** is derived. It is useful for feature-level sensitivity analyses,
  not as additional independent ECGs.
- **MITDB, LTDB, EDB, Noise Holter** lack the standard 12-lead set. Use them for
  rhythm, quality, low-channel reconstruction or temporal work, not the initial
  12-lead PCA cohort.

## 6. Dataset relationships

See [[dataset_relationships]] for the full table.

- PTB-XL 100 Hz and 500 Hz are paired representations of the same records.
- PTB-XL+ is derived from PTB-XL 1.0.3.
- PTB-XL and PTBDB share PTB institutional lineage; exact overlap is unverified.
- MITDB and LTDB share the MIT-BIH lineage but are different record sets.
- Nine archives duplicate extracted directories; they were preserved and not
  re-extracted.
- PTBDB was fully extracted into `datasets/ptb-diagnostic-ecg-database-1.0.0/`
  after the initial audit; all 549 headers, 549 `.dat` and 549 `.xyz` files are
  present.

## 7. Recommended initial PCA study cohort

**Primary cohort: PTB-XL 1.0.3, 100 Hz, patient-aware stratified folds.**

Reasons:

1. It is the largest local general-purpose 12-lead cohort (21,799 records,
   18,869 patients) with a standard lead set and 10-second records.
2. It provides paired 100 Hz and 500 Hz signals, enabling a same-record sampling
   sensitivity analysis without creating an independent second cohort.
3. It has patient IDs and stratified folds, so patient leakage can be controlled.
4. It has extensive SCP labels and noise/device metadata for subgroup and
   robustness analysis.
5. Existing exploratory PCA work already used PTB-XL folds 1–8 / 9 / 10.

**Initial protocol shape:**

- Fit on folds 1–8, validate on fold 9, keep fold 10 untouched.
- Fit PCA on 100 Hz 12-lead records, centred per record.
- Evaluate reconstruction error and effective rank with explicit tolerances.
- Repeat the same protocol on 500 Hz *as a paired sensitivity analysis*, not as
  an independent cohort.
- Report patient-level aggregates and keep records from one patient in one split.
- Do not include PTB-XL+ as extra records.
- Use PTBDB/LUDB/Brugada only as external or out-of-cohort checks after the
  primary protocol is frozen.

**Not recommended for the initial cohort:**

- PTB-XL+ (derived, no independent raw signals; median-beat units suspect).
- MITDB, LTDB, EDB, Noise Holter (not standard 12-lead; different durations and
  channel meanings).
- Pooled 100/500 Hz or pooled PTB-XL+PTBDB as if independent.

## 8. Integrity findings and limitations

1. Noise Holter is incomplete: 6,255 listed vs 6,130 actual records; 125 missing;
   subjects 234–239 absent; subject 233 partial; README claims 258 subjects but
   local prefixes = 310; README claims 200/256 Hz but local headers are 200 Hz.
2. PTB-XL+ `unig_features` has 4 fewer rows than PTB-XL; 12SL median beats omit
   885 records relative to 21,799. Any feature analysis must explicitly handle
   missing records.
3. PTB-XL+ median-beat amplitudes are implausible in mV; do not use them for
   physical PCA without calibration validation.
4. LUDB `adc_res=0` is not a real resolution; use the header gain and known
   16-bit storage instead.
5. MITDB contains 48 primary records plus 23 `x_mitdb` auxiliary records; do not
   count 71 as 71 independent patients.
6. PTBDB was extracted after the initial audit; the archive and extracted
   directory are now duplicate copies (about 1.7 GB compressed / larger
   uncompressed). Preserve the archive unless the researcher decides otherwise.
7. Dataset DOIs are not all recorded locally; only LUDB records its DOI in the
   local README. Verify source DOIs before publication.
8. This audit did not perform a full-record signal scan for every record. It
   checked all headers for structural consistency and representative signals.

## 9. Audit method

- Inventoried `datasets/` and archive contents without extracting duplicates.
- Parsed WFDB headers with `wfdb.rdheader`; checked `.dat` pairing and lead/FS
  combinations.
- Read representative records with `wfdb.rdrecord`, checked finite values,
  ranges, units and digital-to-physical reconstruction.
- Parsed PTB-XL, PTB-XL+, Brugada and LUDB tabular metadata.
- Verified the newly extracted PTBDB directory: 549 headers, 549 `.dat`, 549
  `.xyz`, 290 patient directories.
- Did not modify, resample, filter, merge or PCA-transform any dataset.

## 10. Conclusion

The local collection is sufficient to start a serious 12-lead PCA study using
PTB-XL 1.0.3. The other 12-lead resources are useful for external checks, but
they are not interchangeable with PTB-XL and several are derived, selected or
small. Low-channel datasets should be scoped to their own questions. Noise
Holter requires packaging verification before any cohort-level use.

**Recommended immediate next step:** freeze a PTB-XL 100 Hz primary PCA protocol
with patient-aware folds; treat 500 Hz as a paired sensitivity analysis; defer
cross-dataset pooling until sampling, duration, lead order and cohort
relationships are explicitly harmonised.
