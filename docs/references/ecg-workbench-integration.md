# ECG Workbench Integration — Challenge 2020 Manual Audit

- **Upstream repo:** <https://github.com/blacxsnow/ecg-workbench>
- **Vendored copy:** `tools/ecg-workbench/` (cloned at commit `d1754a3`, `.git` removed)
- **Dataset links:** `datasets/ecg-workbench-links/` (symlinks; ignored by Git)
- **Launcher:** `tools/run-ecg-workbench.sh`
- **URL:** <http://127.0.0.1:5001>

## Why a modification was needed

The upstream `WFDBAdapter` detects a source directory via recursive `.hea`
files, but when no root `RECORDS` file exists it only lists `.dat` files:

```python
for sub in sorted(self.path.iterdir()):
    if sub.is_dir():
        for f in sorted(sub.glob('*.dat')):
            recs.append(f'{sub.name}/{f.stem}')
```

The Challenge 2020 release uses:

```text
training/<source>/g<N>/RECORDS
training/<source>/g<N>/<record>.hea
training/<source>/g<N>/<record>.mat
```

so the upstream adapter finds the source but lists **0 records**. A dedicated
adapter was added.

## Changes made

### New: `workbench/adapters/challenge2020_adapter.py`

- Detects a Challenge source directory containing `g<N>/RECORDS` + `.hea`/`.mat`.
- Lists records as `g1/I0001`, `g1/I0002`, … across all groups.
- Loads signals with `wfdb.rdsamp` (the MATLAB-v4 `16x1+24` files work directly).
- Returns no annotations (the public release has no `.atr`/`.ann` files).
- Parses `# Age`, `# Sex`, `# Dx`, `# Rx`, `# Hx`, `# Sx` and resolves SNOMED
  codes against `dx_mapping_scored.csv` / `dx_mapping_unscored.csv`.
- Returns `dx_codes` with `code`, `name`, `acronym`, and `scored`.

### `workbench/adapters/base.py`

- Added `_json_signal()`: converts NaN/inf to JSON `null`.
- `get_segment()` now emits `null` for missing samples instead of `NaN`.

This is required for INCART I0002 (V6) and I0069 (V4): Flask/Waitress would
otherwise emit invalid JSON (`NaN`), and Plotly could not draw the gaps.

### `workbench/adapters/__init__.py` and `workbench/discover.py`

- Exported and registered `Challenge2020Adapter` before `WFDBAdapter`.

### `workbench/app.py`

- Added `--host` (default `127.0.0.1`) instead of binding `0.0.0.0` by default.
- Use `--host 0.0.0.0` explicitly if remote access is intended.

### Label mapping

Copied into `workbench/adapters/data/`:

- `dx_mapping_scored.csv`
- `dx_mapping_unscored.csv`

Source: `third_party/evaluation-2020/`.

## Dataset links

`datasets/ecg-workbench-links/` contains relative symlinks:

| Link | Target | Records |
|---|---|---:|
| `cpsc_2018` | `../challenge-2020-1.0.2/training/cpsc_2018` | 6,877 |
| `cpsc_2018_extra` | `../challenge-2020-1.0.2/training/cpsc_2018_extra` | 3,453 |
| `georgia` | `../challenge-2020-1.0.2/training/georgia` | 10,344 |
| `ptb` | `../challenge-2020-1.0.2/training/ptb` | 516 |
| `ptb-xl` | `../challenge-2020-1.0.2/training/ptb-xl` | 21,837 |
| `st_petersburg_incart` | `../challenge-2020-1.0.2/training/st_petersburg_incart` | 74 |
| `ptb_local` | `../ptb-diagnostic-ecg-database-1.0.0` | 549 |

The local PTB-XL 1.0.3 copy is not linked: it has no root `RECORDS` file and
the upstream `PTBXLAdapter` expects one. The Challenge `ptb-xl` source is used
instead.

## Launch

```bash
tools/run-ecg-workbench.sh
```

Then open <http://127.0.0.1:5001>.

The launcher sets `ECG_DATA_DIR` to the links directory and runs from the
vendored workbench copy in the `medresearch` Conda environment.

## Verified API checks

```text
/api/config  -> data_dir=.../datasets/ecg-workbench-links, dataset_count=7
/api/dbs     -> 6 Challenge sources + ptb_local with correct counts
/api/records?db=st_petersburg_incart&q=I0002 -> g1/I0002
/api/diagnosis?db=st_petersburg_incart&record=g1/I0002
  -> CHD, VTrig, VPVC (all unscored)
/api/segment?...record=g1/I0002&lead=V6&segment=0
  -> 2,570 samples, all null (defect)
/api/segment?...record=g1/I0069&lead=V4&segment=58
  -> 2,570 samples, 1,233 null (defect onset)
```

No `NaN` token is present in the JSON responses.

## Manual inspection tips

- **I0002 / V6**
  - Segment 0 (0–10 s): all `null` — the channel is at the `-32768` sentinel.
  - Segments ~67–70 (670–704 s): brief valid signal.
  - Segments ~71+ (704 s onward): flat line at `+32.767 mV` (the `+32767` rail).
- **I0069 / V4**
  - Segment 58 (580–590 s): defect onset at 584.05 s; intermittent `null` gaps.
  - Segment 59+ (590 s onward): intermittent `null` gaps to 1800 s.
  - The start of the record also shows a `+32767` rail block in the rail mask.

The viewer draws `null` as a gap and `+32767` as a flat line, so both defect
types are visible without modifying the signal.

## Limitations

- The main UI uses one lead per panel; add leads one at a time. A 12-lead grid
  component exists (`MultiLeadChart.svelte`) but is not wired into `App.svelte`.
- No frontend rebuild was performed; the prebuilt static assets are used and
  the changes are backend-only.
- The Challenge release has no beat/rhythm annotations, so the annotation
  toggles are empty for these datasets.
- The diagnosis panel shows the acronym; the SNOMED code is in the tooltip.
  The `scored` flag is available in the API but not rendered by the upstream
  panel.
- Bind address defaults to `127.0.0.1`; do not expose the viewer publicly with
  patient data.

## Stop / restart

The server is a background process. Stop it with:

```bash
pkill -f 'workbench.app'
```

Restart with `tools/run-ecg-workbench.sh`.
