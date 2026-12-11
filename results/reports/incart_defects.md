# INCART Defect Plots — Manual Validation

- Records scanned: **74**
- Records with non-finite samples: **2**
- Affected record-lead pairs: **2**

The INCART files store int16 samples. WFDB maps the int16 sentinel `-32768` to NaN in `p_signal`. The `+32767` rail is also present in some affected leads and is plotted separately.

## Affected records

| Record | Lead | Non-finite | Fraction | -32768 | +32767 | Non-rail | Runs | First bad (s) | Last bad (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| I0002 | V6 | 172079 | 0.372 | 172079 | 290448 | 73 | 2 | 0.00 | 703.73 |
| I0069 | V4 | 295384 | 0.639 | 295384 | 9294 | 157922 | 120 | 584.05 | 1800.00 |

## Figures

### I0002 — V6

- [12-lead overview](../figures/incart_defects/I0002_overview.png)
- [Defect detail and zoom](../figures/incart_defects/I0002_V6_defect.png)
- [Rail mask](../figures/incart_defects/I0002_rail_mask.png)

### I0069 — V4

- [12-lead overview](../figures/incart_defects/I0069_overview.png)
- [Defect detail and zoom](../figures/incart_defects/I0069_V4_defect.png)
- [Rail mask](../figures/incart_defects/I0069_rail_mask.png)

## Interval table

The full interval list is in `results/tables/incart_defects/incart_defect_intervals.csv`.

## Interpretation caution

These are source-data defects, not plotting artifacts. The affected leads must be masked or excluded before signal analysis. Do not interpolate or repair them without documenting the decision.
