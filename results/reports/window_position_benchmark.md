# Model window-position sensitivity benchmark

Measures the same annotated QRS/beat at different positions inside a 10 s input.

## Arms

- **long**: MIT-BIH / INCART 30 min records; the same beat is slid through a 10 s window without padding.
- **tiled**: LUDB / ISP 10 s records; `[S, S, S]` periodic tiling, target selected from 3–7 s so the join is at least 3 s away.

## Boundary context and recommended overlap

| Model | Arm | Dataset | Centre sensitivity | Sensitivity margin | Localisation margin | Required margin | Recommended overlap |
|---|---|---|---:|---:|---:|---:|---:|
| yolo1d | long | mitdb | 1.000 | 0.50 s | 0.50 s | 0.50 s | 1.30 s |
| yolo1d | long | incart | 1.000 | 0.50 s | 0.50 s | 0.50 s | 1.30 s |
| yolo1d | tiled | ludb | 1.000 | 0.50 s | 0.50 s | 0.50 s | 1.30 s |
| yolo1d | tiled | isp | 1.000 | 0.50 s | 0.50 s | 0.50 s | 1.30 s |
| openecg | long | mitdb | 1.000 | 0.50 s | 0.50 s | 0.50 s | 1.30 s |
| openecg | long | incart | 1.000 | 0.50 s | 0.50 s | 0.50 s | 1.30 s |
| openecg | tiled | ludb | 1.000 | 1.25 s | 1.00 s | 1.25 s | 2.80 s |
| openecg | tiled | isp | 1.000 | 0.75 s | 0.50 s | 0.75 s | 1.80 s |
| semiseg | long | mitdb | 1.000 | 0.50 s | 4.00 s | 4.00 s | 8.30 s |
| semiseg | long | incart | 0.950 | 0.50 s | 4.00 s | 4.00 s | 8.30 s |
| semiseg | tiled | ludb | 1.000 | 0.50 s | 3.50 s | 3.50 s | 7.30 s |
| semiseg | tiled | isp | 1.000 | 0.50 s | 4.00 s | 4.00 s | 8.30 s |

## Position summary

| Model | Arm | Dataset | Edge sensitivity | Centre sensitivity | Min sensitivity | Max centre MAE |
|---|---|---|---:|---:|---:|---:|
| yolo1d | long | mitdb | 1.000 | 1.000 | 1.000 | 14.56 |
| yolo1d | long | incart | 1.000 | 1.000 | 1.000 | 7.60 |
| yolo1d | tiled | ludb | 1.000 | 1.000 | 1.000 | 6.03 |
| yolo1d | tiled | isp | 1.000 | 1.000 | 1.000 | 5.82 |
| openecg | long | mitdb | 0.992 | 1.000 | 0.975 | 3.22 |
| openecg | long | incart | 1.000 | 1.000 | 1.000 | 7.99 |
| openecg | tiled | ludb | 0.425 | 1.000 | 0.175 | 21.12 |
| openecg | tiled | isp | 0.967 | 1.000 | 0.900 | 5.34 |
| semiseg | long | mitdb | 1.000 | 1.000 | 1.000 | 43.97 |
| semiseg | long | incart | 0.946 | 0.950 | 0.925 | 52.55 |
| semiseg | tiled | ludb | 1.000 | 1.000 | 1.000 | 47.95 |
| semiseg | tiled | isp | 1.000 | 1.000 | 1.000 | 53.00 |

## OpenECG variable-length context control

| Arm | Dataset | Context | Target sensitivity | Centre MAE |
|---|---|---:|---:|---:|
| long | incart | 5 s | 1.000 | 6.80 |
| long | incart | 10 s | 1.000 | 5.58 |
| long | incart | 20 s | 0.900 | 73.62 |
| long | incart | 30 s | 0.825 | 236.85 |
| long | mitdb | 5 s | 1.000 | 2.75 |
| long | mitdb | 10 s | 1.000 | 3.02 |
| long | mitdb | 20 s | 1.000 | 5.58 |
| long | mitdb | 30 s | 0.975 | 25.05 |
| tiled | isp | 5 s | 1.000 | 4.45 |
| tiled | isp | 10 s | 1.000 | 3.95 |
| tiled | isp | 20 s | 0.000 | 779.92 |
| tiled | ludb | 5 s | 1.000 | 8.60 |
| tiled | ludb | 10 s | 1.000 | 7.28 |
| tiled | ludb | 20 s | 0.000 | 1210.03 |
| tiled | ludb | 30 s | 0.000 | 5184.32 |

## Files

- `metrics_by_position.csv`
- `timestamp_consistency.csv`
- `boundary_context_summary.csv`
- `variable_summary.csv` (OpenECG variable-length control)
- `figures/window_position_benchmark/`

All row-level outputs remain local-only where required.
