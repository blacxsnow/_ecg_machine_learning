# Filtered vs Unfiltered Individual-Record PCA — PTB-XL 100 Records

## 1. Objective and scope

Compare individual-record PCA reconstruction of the same 100 PTB-XL 1.0.3
records at 100 Hz under two paired conditions:

1. original, unfiltered physical signals;
2. zero-phase Butterworth bandpass-filtered signals.

This is a descriptive paired experiment. It does not use a population PCA basis
and does not make a clinical or diagnostic claim.

## 2. Cohort

- Source: PTB-XL 1.0.3, `records100`.
- 100 records from 100 distinct patients.
- Selection method: unique patient IDs shuffled with `numpy.random.default_rng`;
  one record chosen per selected patient with the same generator.
- Seed: `20261209`.
- All records: 12 leads, 100 Hz, 1,000 samples, 10 s, physical mV.
- Calibration check: maximum `|p_signal − (d_signal − baseline)/gain|` = `0.0`
  mV for every selected record.
- Manifest: `results/tables/pca_filtered_unfiltered_100_records/cohort_manifest.csv`
- Manifest SHA-256: `e153dd95004f4704be2e1ea4a6c3375ae5815c4f33fab897152009c3e0eca6ae`

Selected fold distribution (not used for fitting in this per-record experiment):
folds 1–10 = 11, 10, 19, 9, 10, 5, 9, 11, 7, 9.

## 3. Filtering specification

No existing filtering specification was found in the reusable PCA/experiment
modules, so a conservative specification was selected and recorded:

| Parameter | Value |
|---|---|
| Family | Butterworth |
| Type | Bandpass |
| Order | 4 |
| Passband | 0.5–40 Hz |
| Implementation | `scipy.signal.butter(..., output="sos")` + `sosfiltfilt` |
| Phase | Zero-phase forward-backward |
| Edge handling | `padtype="odd"`, `padlen=60` |
| Applied to | Each lead independently, physical mV |

Original signals are held only in memory. No raw dataset file was overwritten.
Filtering alteration is evaluated separately from PCA reconstruction error.

## 4. PCA method

For each record and condition, \(X\in\mathbb{R}^{1000\times12}\):

1. centre each lead across time;
2. compute the SVD of the centred matrix;
3. reconstruct using the first \(k\) components;
4. restore the original per-lead means.

\(k\in\{2,3,5,6,8,12\}\). No population basis is used. The \(k=12\) case is the
numerical full-rank baseline.

Metrics:

- reconstruction RMSE in mV and µV;
- relative Frobenius error, \(\|X-\hat X\|_F/\|X\|_F\);
- component and cumulative explained variance;
- per-lead RMSE;
- paired filtered-minus-unfiltered differences across the same 100 records;
- filtering alteration \(E_{\text{filter}}=X_{\text{unfiltered}}-X_{\text{filtered}}\).

## 5. Validation

- 100 records and 100 unique patients selected.
- All records: 12 leads, 100 Hz, 1,000 samples, finite physical mV values.
- Calibration residual exactly zero for every selected record.
- SVD rank = 12 for every record.
- \(k=12\) reconstruction error is numerically zero (mean RMSE about
  \(2.8\times10^{-13}\,\mu V\)).
- Tests cover cohort selection, filter shape/finite output, bandpass behavior,
  PCA dimensions, centering/mean restoration, monotone error with rank,
  full-rank baseline and explained-variance bounds.

## 6. Results

### 6.1 Reconstruction RMSE across records (µV)

| Condition | k | Mean | Median | SD | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| unfiltered | 2 | 59.797 | 53.036 | 35.583 | 32.894 | 24.754 | 105.487 |
| filtered | 2 | 40.666 | 35.668 | 21.132 | 18.532 | 20.751 | 73.825 |
| unfiltered | 3 | 36.040 | 30.186 | 22.492 | 23.209 | 16.328 | 64.925 |
| filtered | 3 | 22.721 | 20.931 | 10.751 | 8.193 | 11.877 | 44.353 |
| unfiltered | 5 | 15.296 | 12.747 | 9.410 | 9.605 | 7.044 | 31.937 |
| filtered | 5 | 9.507 | 8.485 | 4.961 | 3.796 | 5.271 | 14.227 |
| unfiltered | 6 | 9.595 | 8.427 | 6.512 | 5.519 | 4.295 | 18.799 |
| filtered | 6 | 5.956 | 5.380 | 3.087 | 2.662 | 3.448 | 10.347 |
| unfiltered | 8 | 0.18869 | 0.18830 | 0.00363 | 0.00406 | 0.18300 | 0.19476 |
| filtered | 8 | 0.16943 | 0.16917 | 0.00442 | 0.00499 | 0.16329 | 0.17784 |
| unfiltered | 12 | 2.61e-13 | 1.87e-13 | 2.45e-13 | 1.22e-13 | 1.07e-13 | 6.21e-13 |
| filtered | 12 | 2.83e-13 | 1.90e-13 | 3.07e-13 | 1.71e-13 | 9.61e-14 | 7.84e-13 |

### 6.2 Relative Frobenius error across records

| Condition | k | Mean | Median | SD | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| unfiltered | 2 | 0.27645 | 0.26670 | 0.09553 | 0.14661 | 0.14585 | 0.43898 |
| filtered | 2 | 0.20253 | 0.19277 | 0.05876 | 0.06814 | 0.13230 | 0.32177 |
| unfiltered | 3 | 0.16833 | 0.16082 | 0.06578 | 0.09363 | 0.09024 | 0.28239 |
| filtered | 3 | 0.11575 | 0.10913 | 0.03577 | 0.03525 | 0.07234 | 0.18560 |
| unfiltered | 5 | 0.07236 | 0.06630 | 0.02974 | 0.04290 | 0.03169 | 0.12494 |
| filtered | 5 | 0.04869 | 0.04476 | 0.01528 | 0.01883 | 0.02896 | 0.07731 |
| unfiltered | 6 | 0.04542 | 0.04134 | 0.01935 | 0.02756 | 0.01875 | 0.08108 |
| filtered | 6 | 0.03068 | 0.02889 | 0.01022 | 0.01437 | 0.01642 | 0.04848 |
| unfiltered | 8 | 0.0009968 | 0.0009825 | 0.0003413 | 0.0004218 | 0.0004924 | 0.0016205 |
| filtered | 8 | 0.0009514 | 0.0009406 | 0.0003340 | 0.0003988 | 0.0004514 | 0.0015781 |
| unfiltered | 12 | 1.20e-15 | 9.57e-16 | 9.30e-16 | 4.35e-16 | 6.11e-16 | 2.24e-15 |
| filtered | 12 | 1.39e-15 | 9.91e-16 | 1.33e-15 | 5.26e-16 | 6.10e-16 | 3.73e-15 |

### 6.3 Paired differences: filtered minus unfiltered

| Metric | k | Mean | Median | SD | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| RMSE (µV) | 2 | −19.132 | −13.177 | 24.608 | 27.048 | −65.736 | 2.105 |
| RMSE (µV) | 3 | −13.319 | −8.615 | 16.435 | 19.090 | −43.097 | 0.571 |
| RMSE (µV) | 5 | −5.789 | −4.161 | 6.319 | 8.170 | −16.804 | 0.191 |
| RMSE (µV) | 6 | −3.639 | −2.466 | 4.205 | 4.677 | −10.829 | −0.028 |
| RMSE (µV) | 8 | −0.01926 | −0.01931 | 0.00222 | 0.00247 | −0.02229 | −0.01551 |
| RMSE (µV) | 12 | 2.16e-14 | −1.65e-14 | 2.38e-13 | 1.32e-13 | −1.87e-13 | 3.22e-13 |
| Relative Frobenius | 2 | −0.07392 | −0.06334 | 0.08721 | 0.11555 | −0.21947 | 0.00700 |
| Relative Frobenius | 3 | −0.05258 | −0.04176 | 0.05612 | 0.09124 | −0.14610 | 0.00095 |
| Relative Frobenius | 5 | −0.02367 | −0.01952 | 0.02266 | 0.03561 | −0.06339 | 0.00235 |
| Relative Frobenius | 6 | −0.01473 | −0.01239 | 0.01461 | 0.02209 | −0.03951 | 0.00006 |
| Relative Frobenius | 8 | −4.54e-5 | −7.91e-5 | 1.42e-4 | 6.37e-5 | −1.72e-4 | 1.81e-4 |
| Relative Frobenius | 12 | 1.93e-16 | −3.61e-17 | 1.18e-15 | 5.73e-16 | −7.30e-16 | 2.00e-15 |

### 6.4 Filtering alteration (separate from PCA error)

| Metric | Mean | Median | SD | IQR | p05 | p95 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| Filter RMSE (µV) | 94.826 | 62.668 | 191.467 | 67.760 | 15.536 | 178.674 | 1910.299 |
| Filter relative Frobenius | 0.3634 | 0.3222 | 0.2072 | 0.3059 | 0.0850 | 0.7497 | 0.9921 |

The filtered signal is not a small perturbation of the original. Its mean
alteration is about 95 µV, with a 95th percentile of about 179 µV and a maximum
near 1.91 mV.

### 6.5 Per-lead reconstruction RMSE at k=6 (µV)

| Lead | Unfiltered mean | Filtered mean | Unfiltered median | Filtered median |
|---|---:|---:|---:|---:|
| I | 5.273 | 2.009 | 2.534 | 0.915 |
| II | 4.726 | 1.883 | 2.218 | 0.994 |
| III | 2.783 | 1.293 | 1.432 | 0.696 |
| aVR | 4.855 | 1.909 | 2.411 | 1.004 |
| aVL | 3.481 | 1.444 | 1.734 | 0.718 |
| aVF | 2.769 | 1.160 | 1.180 | 0.719 |
| V1 | 10.851 | 5.914 | 6.718 | 3.505 |
| V2 | 9.103 | 5.988 | 6.777 | 4.414 |
| V3 | 10.637 | 7.514 | 8.835 | 7.117 |
| V4 | 11.024 | 7.406 | 9.363 | 7.111 |
| V5 | 12.288 | 8.170 | 10.000 | 7.715 |
| V6 | 12.240 | 8.810 | 10.653 | 8.229 |

Full per-lead summaries for all k are in
`results/tables/pca_filtered_unfiltered_100_records/per_lead_summary.csv`.

### 6.6 Mean cumulative explained variance

| Components | Unfiltered | Filtered |
|---:|---:|---:|
| 1 | 0.6953 | 0.7392 |
| 2 | 0.9142 | 0.9555 |
| 3 | 0.9672 | 0.9853 |
| 5 | 0.9939 | 0.9974 |
| 6 | 0.9976 | 0.9990 |
| 8 | 0.999999 | 0.999999 |

The near-unity explained variance at 8 components reflects the very small
12-lead numerical tail in these individual records. It is not a claim that 8
components are physiologically sufficient.

## 7. Figures

All figures are under `results/figures/pca_filtered_unfiltered/`:

- [Representative original and filtered waveforms](../figures/pca_filtered_unfiltered/representative_original_filtered.png)
- [Filtering alteration](../figures/pca_filtered_unfiltered/filter_alteration.png)
- [Reconstruction across k](../figures/pca_filtered_unfiltered/reconstruction_k_comparison.png)
- [RMSE vs components](../figures/pca_filtered_unfiltered/rmse_vs_components.png)
- [Per-record RMSE distributions](../figures/pca_filtered_unfiltered/per_record_rmse_distribution.png)
- [Per-lead RMSE at k=6](../figures/pca_filtered_unfiltered/per_lead_rmse_comparison.png)
- [Explained variance curves](../figures/pca_filtered_unfiltered/explained_variance_curves.png)

## 8. Observations

1. PCA reconstruction error decreases with \(k\) in both conditions; \(k=12\)
   reproduces the signal to numerical precision.
2. Filtered signals have lower reconstruction error against their own filtered
   target at every reported \(k<12\). The paired mean difference is about
   −19.1 µV at \(k=2\), −13.3 µV at \(k=3\), −5.8 µV at \(k=5\), −3.6 µV at
   \(k=6\), and −0.019 µV at \(k=8\).
3. Filtering changes the explained-variance distribution. Mean cumulative EVR
   at 2 components is 0.914 unfiltered and 0.956 filtered.
4. Filtering alteration is large relative to the reconstruction error at
   \(k=8\): mean filter RMSE about 94.8 µV versus PCA RMSE about 0.17–0.19 µV.
5. Per-lead reconstruction errors are highest in V1–V6 and lowest in the limb
   leads, with a similar ordering in both conditions.

## 9. Interpretation and cautions

- **Do not interpret lower filtered PCA error as better physiological fidelity.**
  The filtered signal is a different target. Removing high-frequency content and
  baseline variation reduces the variance that PCA must reconstruct; lower
  reconstruction error is therefore expected and cannot be interpreted as
  improved diagnostic or physiological representation.
- The filtering alteration (mean about 95 µV) is much larger than the PCA
  residual at \(k=8\). A comparison that reports only PCA error without the
  filter alteration would be misleading.
- Individual-record PCA describes within-record linear structure. It does not
  establish a population basis, cross-patient generalization or clinical
  validity.
- The selected 0.5–40 Hz Butterworth specification is a documented, conservative
  engineering choice, not a clinically optimized filter. Different cutoffs or
  orders would produce different filtered targets.
- The 100-record cohort is a fixed random sample of 100 distinct patients, not a
  prevalence-representative cohort. Descriptive distributions are reported;
  no inferential test or confidence interval is claimed.

## 10. Deliverables and reproducibility

Configuration:
`results/tables/pca_filtered_unfiltered_100_records/configuration.json`

Cohort manifest:
`results/tables/pca_filtered_unfiltered_100_records/cohort_manifest.csv`

Numerical outputs:

- `record_metrics.csv` — per-record, condition, k, RMSE, relative error, EVR and per-lead RMSE
- `pca_spectrum.csv` — all 12 components per record/condition
- `filter_metrics.csv` — filtering alteration per record
- `distribution_summary.csv` — mean/median/SD/IQR/percentiles
- `paired_differences.csv` — filtered minus unfiltered paired differences
- `per_lead_summary.csv` — per-lead distributions
- `filter_per_lead_summary.csv` — filtering alteration per lead
- `explained_variance_summary.csv` — mean/median EVR curves
- `filter_summary.csv` — aggregate filtering alteration

Run command:

```bash
conda run -n medresearch python experiments/02_pca_filtered_unfiltered_100_records.py
```

Tests:

```bash
conda run -n medresearch python -m pytest -q
```

Filtered/unfiltered PCA tests cover cohort selection, filter behavior, PCA
dimensions, centering/mean restoration, monotone error with rank, numerical
stability and the \(k=12\) baseline.
