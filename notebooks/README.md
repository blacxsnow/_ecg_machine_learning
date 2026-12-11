# Notebook archive

The original notebooks are preserved here unchanged as historical research
records. They are **not** the canonical implementation and are not guaranteed
to run after the directory reorganization.

Canonical code now lives in `ecg_ml/` and `experiments/`.

| Notebook | Status | Canonical location |
|---|---|---|
| `adc-qunatizer.ipynb` | working demonstration | `ecg_ml/calibration.py` |
| `basics_pca.ipynb` | working demonstration | `ecg_ml/linear_algebra.py` |
| `corr_covar_pca.ipynb` | **defective output**: ECG array overwritten by a synthetic example before the final RMSE cells | `ecg_ml/linear_algebra.py`, `ecg_ml/pca.py` |
| `mit-bih.ipynb` | working demonstration | `ecg_ml/io.py`, `ecg_ml/calibration.py` |
| `ptb_full_pca.ipynb` | partially broken: imports a missing `lib.ptblx_plot` and calls undefined `load_`; population PCA cells produced results | `ecg_ml/pca.py`, `ecg_ml/metrics.py`, `experiments/01_pca_reconstruction_100hz.py` |
| `ptb_pca_n+.ipynb` | empty file | none |
| `ptb_pca_n200.ipynb` | empty file | none |
| `ptb_pca_study.ipynb` | working single-record study | `ecg_ml/pca.py`, `ecg_ml/leads.py` |
| `signal-study.ipynb` | working demonstration | `ecg_ml/sampling.py` |
| `svd.ipynb` | working demonstration | `ecg_ml/linear_algebra.py` |
| `synthetic_limbs.ipynb` | working demonstration | `ecg_ml/leads.py` |

The relocation does not alter notebook contents. Relative paths inside them
may no longer resolve.
