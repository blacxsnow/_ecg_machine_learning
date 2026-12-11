# Full-Cohort PCA Reconstruction: Sampling Rate × Filtering

**Dataset:** PTB-XL 1.0.3  
**Records:** 21,799 paired 100 Hz / 500 Hz records  
**Patients:** 18,869  
**Experiment type:** descriptive, individual-record PCA; no population PCA basis

## 1. Executive summary

All eligible PTB-XL records were processed under four paired conditions:

1. 100 Hz — unfiltered
2. 100 Hz — filtered
3. 500 Hz — unfiltered
4. 500 Hz — filtered

No records were excluded. All 21,799 records have paired 100 Hz and 500 Hz
signals; calibration sampling returned zero difference. The official folds are
patient-disjoint.

The pilot's structural result generalises: the near-perfect \(k=8\)
reconstruction is still dominated by the exact rank-8 lead construction. Across
the full cohort, the median empirical PCA8/structural8 residual ratio is
0.903 (100 Hz unfiltered), 0.914 (100 Hz filtered), 0.895 (500 Hz unfiltered)
and 0.807 (500 Hz filtered).

Sampling-rate and filtering effects are small relative to the filtering
alteration itself. Filtering lowers PCA reconstruction error against the
filtered target, but the mean filtering alteration is about 77 µV — far larger
than the k=8 PCA residuals. This is not evidence of improved physiological
fidelity.

## 2. Cohort and integrity

| Item | Result |
|---|---|
| Total records | 21,799 |
| Unique patients | 18,869 |
| 100 Hz records | 21,799 |
| 500 Hz records | 21,799 |
| Missing paired files | 0 |
| Exclusions | 0 |
| Sampling | 100 Hz and 500 Hz, 10 s |
| Leads | 12: I, II, III, AVR, AVL, AVF, V1–V6 |
| Units | mV |
| Calibration sample max difference | 0.0 mV at both rates |
| Patient overlap across splits | train–validation 0; train–test 0; validation–test 0 |

Official splits:

| Split | Folds | Records | Patients |
|---|---|---|---|
| Train | 1–8 | 17,418 | 15,023 |
| Validation | 9 | 2,183 | 1,942 |
| Test | 10 | 2,198 | 1,904 |

The test partition was held out from fitting and methodology decisions. This
experiment uses no fitted population parameters; all results are per-record.

## 3. Filtering

Same established filter:

- 4th-order Butterworth band-pass
- 0.5–40 Hz
- SciPy SOS representation
- Zero-phase `sosfiltfilt`
- Odd padding
- Applied independently to each lead

Padding was held constant in **physical time**, not samples:

| Rate | Pad length | Equivalent time |
|---|---:|---:|
| 100 Hz | 60 samples | 0.6 s |
| 500 Hz | 300 samples | 0.6 s |

This is the only rate-specific adaptation; cutoffs and filter order are
unchanged. The full-cohort filtering-alteration pass was computed separately
from PCA error.

## 4. PCA and structural methods

For every record and condition:

- \(X\in\mathbb{R}^{T\times12}\), physical mV;
- centre each lead across time;
- SVD of the centred matrix;
- reconstruct at \(k\in\{2,3,5,6,8,12\}\);
- restore per-lead means.

Structural comparison:

- exact rank-8 subspace from \(I, II, V1,\ldots,V6\) plus the documented limb
  transform;
- exact structural projection residual \(E_{\text{struct8}}\);
- empirical PCA8 residual \(E_{\text{PCA8}}\);
- limb identity residuals;
- singular-value tail energy after component 8;
- ratio \(E_{\text{PCA8}}/E_{\text{struct8}}\).

## 5. Reconstruction results

### 5.1 k=8 reconstruction

| Condition | Mean RMSE (µV) | Median RMSE (µV) | SD | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|---:|
| 100 unfiltered | 0.1941 | 0.1881 | 0.2202 | 0.0050 | 0.1821 | 0.1947 |
| 100 filtered | 0.1749 | 0.1691 | 0.2047 | 0.0053 | 0.1628 | 0.1763 |
| 500 unfiltered | 0.1790 | 0.1778 | 0.1126 | 0.0097 | 0.1653 | 0.1881 |
| 500 filtered | 0.0982 | 0.0969 | 0.0732 | 0.0073 | 0.0884 | 0.1066 |

The means exceed the medians because a small number of records have large
structural/limb residuals (see Section 8). Medians and IQRs are the robust
summary.

### 5.2 Median RMSE across k (µV)

| k | 100 unfiltered | 100 filtered | 500 unfiltered | 500 filtered |
|---:|---:|---:|---:|---:|
| 2 | 50.241 | 33.736 | 50.857 | 31.586 |
| 3 | 30.272 | 20.215 | 30.691 | 18.466 |
| 5 | 12.777 | 8.527 | 12.919 | 7.656 |
| 6 | 8.033 | 5.421 | 8.071 | 4.819 |
| 8 | 0.1881 | 0.1691 | 0.1778 | 0.0969 |
| 12 | 1.89e−13 | 1.86e-13 | 2.00e−13 | 1.77e−13 |

Full mean/SD/IQR/p05/p95 tables are in
`distribution_summary.csv`.

### 5.3 Relative Frobenius error at k=8

| Condition | Mean | Median | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|
| 100 unfiltered | 0.001026 | 0.000994 | 0.000411 | 0.000495 | 0.001569 |
| 100 filtered | 0.000989 | 0.000955 | 0.000382 | 0.000499 | 0.001506 |
| 500 unfiltered | 0.000949 | 0.000931 | 0.000382 | 0.000467 | 0.001462 |
| 500 filtered | 0.000568 | 0.000554 | 0.000225 | 0.000287 | 0.000882 |

## 6. Sampling-rate and filtering effects

### 6.1 500 Hz minus 100 Hz paired RMSE (µV)

| Filtering | k | Mean | Median | SD | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| unfiltered | 2 | 0.542 | 0.419 | 1.966 | 0.685 | −0.860 | 2.234 |
| unfiltered | 6 | 0.075 | 0.158 | 0.625 | 0.312 | −0.897 | 0.705 |
| unfiltered | 8 | **−0.0150** | **−0.0110** | 0.1766 | 0.0118 | −0.0241 | 0.0031 |
| filtered | 2 | −2.051 | −0.977 | 4.254 | 1.607 | −7.587 | 0.008 |
| filtered | 6 | −0.553 | −0.269 | 0.756 | 0.667 | −1.990 | 0.007 |
| filtered | 8 | **−0.0767** | **−0.0722** | 0.1682 | 0.0049 | −0.0781 | −0.0659 |

At k=8 the sampling-rate difference is very small. The 500 Hz filtered
condition has a modestly lower residual, but this is against the 500 Hz
filtered target and is accompanied by substantial filtering alteration.

### 6.2 Filtered minus unfiltered paired RMSE (µV)

| Rate | k | Mean | Median | SD | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100 | 2 | −18.826 | −12.380 | 22.459 | 29.014 | −63.537 | 2.132 |
| 100 | 6 | −3.294 | −2.519 | 3.437 | 4.426 | −9.938 | 0.208 |
| 100 | 8 | **−0.0192** | **−0.0190** | 0.0415 | 0.0027 | −0.0223 | −0.0153 |
| 500 | 2 | −21.419 | −15.150 | 21.836 | 28.556 | −65.094 | −1.094 |
| 500 | 6 | −3.921 | −3.130 | 3.448 | 4.493 | −10.572 | −0.517 |
| 500 | 8 | **−0.0808** | **−0.0803** | 0.0430 | 0.0129 | −0.0957 | −0.0647 |

### 6.3 Filtering alteration (separate from PCA error)

| Rate | Mean (µV) | Median (µV) | SD | IQR | p05 | p95 |
|---|---:|---:|---:|---:|---:|---:|
| 100 | 77.09 | 55.64 | 87.38 | 61.02 | 16.76 | 207.69 |
| 500 | 77.76 | 55.76 | 88.90 | 61.24 | 17.44 | 207.07 |

The filtering alteration is roughly **77 µV mean / 56 µV median**, compared
with k=8 PCA residuals around **0.10–0.19 µV median**. The filtered PCA error is
therefore measured against a materially different target waveform.

## 7. Structural rank-8 comparison

| Condition | Limb median (µV) | Structural8 median (µV) | PCA8 median (µV) | PCA8/structural median | PCA8/structural p05–p95 | Tail energy median |
|---|---:|---:|---:|---:|---:|---:|
| 100 unfiltered | 0.497 | 0.208 | 0.188 | 0.903 | 0.874–0.935 | 9.88e−7 |
| 100 filtered | 0.440 | 0.186 | 0.169 | 0.914 | 0.868–0.963 | 9.12e−7 |
| 500 unfiltered | 0.444 | 0.199 | 0.178 | 0.895 | 0.861–0.929 | 8.68e−7 |
| 500 filtered | 0.248 | 0.122 | 0.097 | 0.807 | 0.718–0.909 | 3.07e−7 |

Structural energy captured at rank 8 is essentially 1 (median 0.999999).
The exact structural residual is nonzero mainly because the limb identities are
not exact at the digitisation/device level; median limb identity residuals are
around 0.25–0.50 µV, with 1.5 µV medians for per-identity maximum residuals.

**Conclusion:** the pilot's structural interpretation generalises. Empirical
PCA8 is only about 10–19% smaller than the exact structural rank-8 residual
across conditions, and the bulk of the tiny k=8 residual is lead construction,
not an additional low-dimensional waveform generator.

## 8. Heterogeneity and outliers

Means are sensitive to a small number of records with large limb/structural
residuals. Examples:

| ECG | Patient | Worst condition | Structural8 (µV) | PCA8 (µV) | Limb residual (µV) |
|---:|---:|---|---:|---:|---:|
| 10565 | 17505 | 500 unfiltered | 2753.6 | 3.81 | 9584.8 |
| 10565 | 17505 | 500 filtered | 999.8 | 3.38 | 3480.1 |
| 6017 | 2694 | 100 filtered | 146.0 | 4.38 | 274.7 |
| 21171 | 10099 | 100 unfiltered | 64.6 | 13.69 | 207.4 |
| 8989 | 14251 | 100 unfiltered | 61.8 | 8.30 | 136.6 |
| 18767 | 8649 | 100 unfiltered | 54.9 | 4.81 | 179.0 |

These records likely contain lead inconsistency, artifact, or a limb-identity
violation. They should be inspected before any cohort-level structural claim is
extended beyond the robust median/IQR summaries.

## 9. Split and patient-level summaries

### k=8 RMSE by split (median, µV)

| Split | 100 unfiltered | 100 filtered | 500 unfiltered | 500 filtered |
|---|---:|---:|---:|---:|
| Train | 0.1882 | 0.1693 | 0.1777 | 0.0971 |
| Validation | 0.1878 | 0.1685 | 0.1782 | 0.0962 |
| Test | 0.1879 | 0.1686 | 0.1778 | 0.0960 |

Train/validation/test summaries are consistent. No test result was used for
tuning.

### Patient-level k=8

| Condition | Mean patient mean (µV) | Median patient mean (µV) | p95 | Maximum |
|---|---:|---:|---:|---:|
| 100 unfiltered | 0.1928 | 0.1881 | 0.1945 | 16.74 |
| 100 filtered | 0.1735 | 0.1691 | 0.1759 | 15.46 |
| 500 unfiltered | 0.1782 | 0.1776 | 0.1878 | 12.49 |
| 500 filtered | 0.0976 | 0.0969 | 0.1061 | 7.47 |

Patient-level distributions are highly concentrated near the median, with a
small high-error tail.

### Cumulative explained variance (mean)

| Components | 100 unfiltered | 100 filtered | 500 unfiltered | 500 filtered |
|---:|---:|---:|---:|---:|
| 1 | 0.6877 | 0.7301 | 0.6867 | 0.7336 |
| 2 | 0.9118 | 0.9535 | 0.9108 | 0.9572 |
| 3 | 0.9666 | 0.9841 | 0.9661 | 0.9860 |
| 6 | 0.9975 | 0.9988 | 0.9975 | 0.9990 |
| 8 | 0.999998 | 0.999999 | 0.999999 | 1.000000 |

## 10. Figures

- [RMSE versus components](../figures/full_cohort_pca_sampling_filter/rmse_vs_components.png)
- [Sampling-rate paired differences](../figures/full_cohort_pca_sampling_filter/sampling_rate_paired_rmse.png)
- [Filtering paired differences](../figures/full_cohort_pca_sampling_filter/filtering_paired_rmse.png)
- [Explained variance](../figures/full_cohort_pca_sampling_filter/explained_variance.png)
- [Structural versus empirical PCA8](../figures/full_cohort_pca_sampling_filter/structural_vs_pca8.png)
- [Patient-level RMSE](../figures/full_cohort_pca_sampling_filter/patient_level_rmse.png)
- [Train/validation/test performance](../figures/full_cohort_pca_sampling_filter/split_performance.png)
- [Filtering alteration](../figures/full_cohort_pca_sampling_filter/filter_alteration_full_cohort.png)

## 11. Interpretation

Supported:

- The structural rank-8 explanation generalises to the full eligible PTB-XL
  cohort.
- The \(k=6\rightarrow8\) transition remains large and is consistent with the
  two limb dimensions plus six precordial dimensions.
- Sampling rate does not materially change the structural conclusion.
- Filtering reduces PCA error against the filtered target, but it substantially
  changes the waveform; lower PCA error is not evidence of better physiological
  fidelity.
- The official patient-disjoint folds show consistent train/validation/test
  behaviour.

Not supported:

- That the ECG has an additional universal eight-dimensional physiological
  generator beyond lead construction.
- That filtering or 500 Hz improves clinical or physiological fidelity.
- That mean PCA error alone is sufficient; the high-error tail and filtering
  alteration must be reported.
- That test results justify parameter changes; no tuning was performed on test.

## 12. Reproducibility and outputs

Run:

```bash
conda run -n medresearch python experiments/05_full_cohort_pca_sampling_filter.py
conda run -n medresearch python experiments/06_filter_alteration_full_cohort.py
conda run -n medresearch python -m pytest -q
```

Tables:

- `cohort_manifest.csv`
- `configuration.json`
- `record_metrics.parquet`
- `structural_metrics.parquet`
- `spectrum.parquet`
- `patient_metrics.parquet`
- `distribution_summary.csv`
- `per_lead_summary.csv`
- `split_summary.csv`
- `paired_rate_summary.csv`
- `paired_filter_summary.csv`
- `structural_summary.csv`
- `limb_identity_summary.csv`
- `spectrum_summary.csv`
- `filter_metrics.parquet`
- `filter_summary.csv`
- `filter_per_lead_summary.csv`
- `filter_paired_rate_summary.csv`
- `run_summary.json`
- `exclusions.csv`

Large Parquet files are retained locally and registered as artifacts; they are
not intended to bloat Git history. The small summary tables, figures and report
are tracked.

## 13. Limitations

- This remains an observational full-cohort analysis of individual-record PCA;
  no population PCA model was fitted.
- The exact structural subspace assumes the documented limb relationships and
  treats precordial leads as independent generators by construction.
- PTB-XL quantisation is 1 µV/LSB; sub-µV limb residuals should not be treated as
  pure biology.
- The filter is a documented engineering choice, not a clinical standard.
- Means are sensitive to a small high-error tail; medians/IQR are preferred.
- No inferential test or confidence interval is claimed.
