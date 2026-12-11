# ECG Workbench Integration — Challenge 2020 Manual Audit

- **Upstream repo:** <https://github.com/blacxsnow/ecg-workbench>
- **Git submodule:** `tools/ecg-workbench/` (pinned at `553898a`; the upstream repository is the URL above)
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
| `ludb` | `../lobachevsky-university-electrocardiography-database-1.0.1` | 200 |
| `isp` | `../isp-ecg-delineation/current-14679837/isp_delineation_dataset` | 475 |
| `mimic` | `../mimic-iv-ecg-1.0/mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0` | 800,035 |
| `mitdb` | `../mit-bih-arrhythmia-database-1.0.0` | 48 |
| `incart` | `../incartdb-1.0.0` | 75 |
| `ikem` | `../ikem-1.0.0` | 98,130 |
| `brugada` | `../brugada-huca-...` | 363 |
| `chapman` | `../ecg-arrhythmia-1.0.0/a-large-scale-...` | 45,152 |
| `ptbxl_local` | `../ptb-xl-a-large-publicly-available-...` | 43,597 (100 Hz + 500 Hz records) |

The local PTB-XL 1.0.3 release is linked as `ptbxl_local`. Its adapter lists
both the 100 Hz and 500 Hz record trees, so its count is 43,597 rather than the
21,799 unique 12-lead recordings. The Challenge `ptb-xl` source remains linked
separately for the Challenge projection.

## Launch

Initialise the pinned submodule once after cloning, then launch:

```bash
tools/setup-workbench.sh
tools/run-ecg-workbench.sh
```

Then open <http://127.0.0.1:5001>.

The launcher sets `ECG_DATA_DIR` to the links directory and runs from the
pinned submodule in the `medresearch` Conda environment. If
`results/tables/full_signal_audit/workbench_review_queue.csv` exists, the
launcher also exports it as `ECG_REVIEW_QUEUE`.

## Review queue

`experiments/33_build_review_queue.py` converts a full-signal audit CSV into
the viewer's record IDs:

```bash
conda run -n medresearch python experiments/33_build_review_queue.py \
  --input results/tables/full_signal_audit/manual_review_queue.csv \
  --out results/tables/full_signal_audit/workbench_review_queue.csv \
  --validate
```

The output adds `db`, `record`, `lead`, `lead_index`, `review_segment`,
`window_start_s`, `raw_duration_s`, `audit_window`, `units`, `rail_run_max`,
`rail_position_s`, `rail_rule`, `flagged_leads`, `flagged_lead_indices`,
`flatline_leads` and `priority` columns. `--validate`
checks that every mapped record has a readable WFDB header; IKEM is skipped
because it is read from HDF5. The priority subset is 14,407 rows; the full
queue is 50,540 rows. Both contain ISP/MIMIC row-level identifiers and are
local-only.

`--drop-flatline` omits records with any exact flatline lead. After the
flatline/nonfinite auto-screen and the sustained-rail correction, the reduced
queue is **7 priority rows** and **36,216 total rows** (4 ISP, 3 MIT-BIH).

### Audit windows

The queue now records the window that produced the audit flag. This prevents
the viewer from opening the wrong part of a long record:

- **Frozen cohort** — the audit reads the cached centre 10 s window. Long PTB
  and INCART records therefore open the centre segment, not segment 0.
- **MIMIC / Chapman / CPSC / Georgia / PTB-XL / ISP / IKEM** — the audit uses
  the full short record, so segment 0 is correct.
- **MIT-BIH / INCART / Brugada / long LUDB** — the audit uses the full source
  record. The queue opens the segment containing the strongest anomaly: the
  rail sample for `digital_rail`, or the maximum-p2p 10 s window for
  `extreme_amplitude` / `outlier_max_p2p`.
- **PTB local `patient220/s0442_re`, lead III** — the source is normal at
  segment 0 but flat from about 40 s onward; the cohort cache uses the centre
  window (segment 5), which is flat. The queue opens segment 5.

A source-level check of all 1,390 cohort flatline records matched the cache
flatline leads in **1,390 / 1,390** cases.

### Tag definitions

- **`flatline`** — the lead has zero peak-to-peak range over the audit window.
- **`digital_rail`** — a sustained run (≥5 consecutive samples; ≥10 for ISP)
  at the ADC format limit for that lead: 16-bit `-32768/32767`, 24-bit, 32-bit,
  8-bit `-127/127`, format 212 `-2048/2047`, or format 310 `-1024/1023`. It
  means clipping/saturation or a sentinel value, not a physiological waveform.
  A single full-scale sample is common for normal 8-bit peaks and is not a rail.
  8-bit ISP uses a symmetric ±127 range and never emits `-128`, so `-127` is
  the negative rail. ISP runs of 5–9 samples are `quantization_peak`.
- **`all_zero`** — every lead is exactly zero.
- **`low_amplitude`** — the largest absolute lead value is below 0.05 mV
  (50 mkv = 50 µV for ISP).
- **`extreme_amplitude`** — the largest lead peak-to-peak range exceeds 20 mV
  (50,000 mkv = 50 mV for ISP).
- **`nonfinite`** — at least one sample is NaN or infinite.

### Tag validation

The audit tags were rechecked against the raw source, not just the cache:

| Dataset | Checked | Mismatches |
|---|---:|---:|
| Frozen cohort | 3,185 flagged records | 1 cache resampling artifact |
| ISP | 475 | 0 |
| MIT-BIH | 3 | 0 |
| INCART | 29 | 0 |
| Brugada | 1 | 0 |
| LUDB | 2 | 0 |
| MIMIC | 200 per tag sample | 0 |
| IKEM | 190 flatline + 5 rail + 200 extreme | 0 |

The one cohort artifact is `incart:I58` V4: the source centre window is a
nonzero constant rail, but resampling a nonzero constant introduces artificial
variation. The queue generator now rechecks exact flatline from the raw source
centre window for cohort rows. This added V4 to the partial-record manifest and
removed the record from the manual queue.

Rail detection is now per lead, using each lead's own WFDB format limit, so
mixed-format records are handled correctly.

### Public cross-checks

| Dataset | Our observation | Public observation | Assessment |
|---|---|---|---|
| MIMIC-IV-ECG | 1,951 flatline records | 1,950 all-zero-lead records | within 1 |
| MIMIC-IV-ECG | 10,554 `digital_rail` records | 10,554 NaN records | exact count; tag corrected |
| Chapman-Shaoxing | 1,365 flatline records | 2,243 excluded, mostly flat leads | consistent |
| Challenge 2020 subset | 25 / 36,778 = 0.068% | 36 / 43,101 = 0.084% | same order |
| PTB-XL | 1 flatline record | no exact flat count | not comparable; 0.14% electrode problems |

MIMIC encodes missing samples as the 16-bit `-32768` sentinel, which WFDB
decodes as NaN. The 10,554 records previously tagged `digital_rail` are now
reclassified as `nonfinite`, auto-screened, documented as partial or complete
no-signal records, and removed from the manual queue.

Public sources:

- <https://vlbthambawita-ecgbench.static.hf.space/datasets/mimic-iv-ecg.html>
- <https://vlbthambawita-ecgbench.static.hf.space/datasets/chapman-shaoxing-arrhythmia.html>
- <https://search-ihi-ecgbench.static.hf.space/datasets/physionet-cinc-challenge-2020.html>
- <https://pmc.ncbi.nlm.nih.gov/articles/PMC7248071>

The viewer reads the queue with `--review-queue` or `ECG_REVIEW_QUEUE` and
stores per-lead decisions in
`~/.config/ecg-workbench/lead_decisions.json` (override with
`--lead-decisions`). Each lead gets a binary `INCLUDE` / `EXCLUDE` decision.
The Review queue panel supports dataset, flag, lead-decision, special-case,
priority and free-text filters. Selecting a row opens the record and flagged
lead directly.

Decisions are written immediately to the JSON file; no save/export step is
required. Rows whose audit flag is record-level have no native flagged lead, so
they receive a stable default review lead (`II` for standard 12-lead datasets,
`II` index 6 for IKEM, first lead for MIT-BIH). The API also falls back to the
record's saved decision when the row's default key does not match, so existing
marks are retained and displayed after changing dataset filters. **Hide done**
hides reviewed rows, not their decisions.

### Double-layer validation

An `EXCLUDE` is accepted only after two layers:

1. **Automated signal check** — the flagged lead is re-read and tested for
   flatline, non-finite samples, all-zero, low/high amplitude, and digital rail
   values where the units are known.
2. **Manual confirmation** — if the automated check does not reproduce the
   flag, or cannot check it, the decision is stored as `PROPOSED` and is not
   used as an effective exclusion until explicitly confirmed.

Unconfirmed exclusions are retained in the decision file and exported
separately. This prevents false-positive audit flags from silently removing
usable leads or records.

### Augmented limb leads

For `III`, `aVR`, `aVL`, `aVF`, an excluded lead is marked `AUGMENTED` only
when both `I` and `II` are present, are not in the record's flagged-lead set,
and are not themselves excluded. The lead is then reconstructed from I and II.
If either source lead becomes flagged or excluded, the augmented flag is
cleared.

### Flatline and nonfinite auto-screen

Two code-screening passes run before manual review:

```text
experiments/35_auto_screen_flatlines.py
  3,532 records, 522 complete drop, 3,010 partial

experiments/36_auto_screen_nonfinite.py
  10,554 records with NaN / -32768 sentinel
  34 complete drop, 10,520 partial, 18,322 affected leads
```

`36_auto_screen_nonfinite.py` also writes the combined queue drop list
`auto_screen_drop_records.csv` (13,939 records). Human decisions are preserved.
Complete no-signal records are dropped from training and evaluation; partial
records are retained for later training with missing-lead handling. The manual
queue is regenerated without any auto-screened record.

### Manual review actions and processed copies

`results/tables/manual_review/decisions.csv` records the manual verdicts,
flags, split points and zero-fill instructions. `experiments/37_apply_manual_review.py`
applies include/exclude decisions and record flags to the Workbench.
`experiments/38_apply_signal_actions.py` writes backed-up, zero-filled WFDB
copies under `datasets/ecg-workbench-processed/`; source datasets are never
modified.

The process also documents the ISP rail correction: ISP has 475 records, the
old any-sample rule flagged 461, and the sustained-run rule (≥5 samples) leaves
36 records with a rail run, 13 of them priority.

See `results/reports/manual_review_investigations.md` for the per-record
findings, PTB-XL pacing/noise proportions, and the recommended noise-filter
pipeline.

### Training and evaluation manifests

`experiments/34_lead_decision_manifests.py` joins the exported decision CSV to
the frozen cohort manifest and writes local-only manifests:

```bash
conda run -n medresearch python experiments/34_lead_decision_manifests.py \
  --api http://127.0.0.1:5001
```

`--api` fetches the CSV from the running Workbench and saves it under
`results/tables/lead_decisions/`. Use `--decisions <file>` for an existing
export. `--review-queue` (default
`results/tables/full_signal_audit/workbench_review_queue.csv`) supplies the set
of reviewed records.

**Training is opt-in.** A record that appears in the review queue enters
training only after an explicit `INCLUDE` lead decision. Queue records with no
decision are marked `awaiting_review` (`in_review_queue=true`,
`training_eligible=false`) and stay in `evaluation_only_records.csv` until
flagged. Records outside the queue keep the previous rule (eligible unless a
lead is confirmed excluded).

Confirmed non-augmented exclusions make a record ineligible for training but
keep it in `evaluation_only_records.csv` for validation/testing. Augmented
records remain training-eligible with a `requires_reconstruction` flag.
Proposed exclusions are listed separately and are not applied.

Auto-screened records are classified separately:

- `complete_drop` — all leads flat/no-signal; excluded from training and
  evaluation.
- `partial_auto` — some leads flat; not in the current training list but
  available via `training_eligible_later_records.csv` with missing-lead
  handling.

The existing Experiment A/B scripts are not modified by this workflow. Their
next run should consume `training_eligible_records.csv` as the explicit drop
list; `training_eligible_later_records.csv` requires a mask-aware or
variable-lead path before use.

## Verified API checks

```text
/api/config  -> data_dir=.../datasets/ecg-workbench-links, dataset_count=16
/api/dbs     -> brugada 363, chapman 45,152, cpsc_2018 6,877,
                cpsc_2018_extra 3,453, georgia 10,344, ikem 98,130,
                incart 75, isp 475, ludb 200, mimic 800,035, mitdb 48,
                ptb 516, ptb-xl 21,837, ptb_local 549, ptbxl_local 43,597,
                st_petersburg_incart 74
/api/records?db=st_petersburg_incart&q=I0002 -> g1/I0002
/api/diagnosis?db=st_petersburg_incart&record=g1/I0002
  -> CHD, VTrig, VPVC (all unscored)
/api/segment?...record=g1/I0002&lead=V6&segment=0
  -> 2,570 samples, all null (defect)
/api/segment?...record=g1/I0069&lead=V4&segment=58
  -> 2,570 samples, 1,233 null (defect onset)
/api/review?priority=1&limit=1
  -> configured=true, total=21, stats.priority_total=21
/api/review?db=mitdb&limit=1
  -> segment 119, anomaly segment, raw_duration_s 1805.556
/api/review?db=ptb_local&limit=1
  -> segment 5, centre 10 s, raw_duration_s 120.012
/api/review/lead  POST decision=exclude
  -> auto_status=confirmed, requires_confirmation=false
/api/review/lead  POST decision=exclude with unknown auto check
  -> auto_status=unknown, requires_confirmation=true
/api/review/leads/export
  -> CSV with decision, confirmed, auto_status and augmented columns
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
- The review queue is not bundled with the viewer. It requires a local audit
  CSV generated by `experiments/33_build_review_queue.py`.
- The Challenge release has no beat/rhythm annotations, so the annotation
  toggles are empty for these datasets.
- The diagnosis panel shows the acronym; the SNOMED code is in the tooltip.
  The `scored` flag is available in the API but not rendered by the upstream
  panel.
- Bind address defaults to `127.0.0.1`; do not expose the viewer publicly with
  patient data.

## Updating the viewer

Development happens in the standalone
[ecg-workbench](https://github.com/blacxsnow/ecg-workbench) repository. To move
this repository to a newer viewer commit or tag:

```bash
git -C tools/ecg-workbench fetch origin
git -C tools/ecg-workbench checkout <commit-or-tag>
git add tools/ecg-workbench
git commit -m "Update ECG Workbench submodule"
```

Do not edit files under `tools/ecg-workbench` from this repository; make viewer
changes upstream and then bump the submodule pointer.

## Stop / restart

The server is a background process. Stop it with:

```bash
pkill -f 'workbench.app'
```

Restart with `tools/run-ecg-workbench.sh`.


## Newly added dataset adapters

The workbench now discovers the benchmark and external-audit datasets directly:

| Dataset | Adapter | Notes |
|---|---|---|
| LUDB | `WFDBAdapter` | 12 leads, 500 Hz, per-lead `.i`…`.v6` annotations |
| ISP delineation | `ISPAdapter` | 12 leads, 1000 Hz, CSV interval annotations |
| MIMIC-IV-ECG | `MIMICIVAdapter` | 12 leads, 500 Hz, per-patient `RECORDS` |
| MIT-BIH Arrhythmia | `WFDBAdapter` | 2 leads, 360 Hz, `.atr` beat annotations |
| INCART | `WFDBAdapter` | 12 leads, 257 Hz, `.atr` beat annotations |
| IKEM 1.0.0 | `IKEMAdapter` | HDF5, 4096×8 int16, no annotations |
| Brugada-HUCA | `WFDBAdapter` | 12 leads, WFDB |
| Chapman-Shaoxing | `MatWFDBAdapter` | directory-based `RECORDS` expanded to `.hea` records |
| PTB-XL 1.0.3 | `PTBXLAdapter` | local 100 Hz and 500 Hz records |

### IKEM details

IKEM is read directly from HDF5; it is **not extracted to WFDB**. Extracting
98,130 records would duplicate roughly 6.7 GB and create a very large file
count without improving access. The adapter:

- lazily indexes `exam_id` across `exams_part_*.hdf5`;
- reads one tracing on demand;
- uses the IKEM lead order **V1, V2, V3, V4, V5, V6, II, I**;
- converts the stored int16 values to mV using **4.88 µV/LSB**;
- returns metadata from `exams.csv` for the diagnosis panel;
- returns no annotations, because IKEM 1.0.0 has none.

## Y-axis and units

The workbench displays the **physical signal values returned by the adapter**.
It does not reproduce the model-training preprocessing (mean centering,
z-scoring, bandpass filtering, 10 s cropping).

| Dataset | Displayed units | Conversion |
|---|---|---|
| LUDB | `mV` | WFDB `p_signal` |
| ISP | `mkv` → `mV` | `mkv` is microvolts; the adapter divides by 1000 before display |
| MIMIC-IV-ECG | `mV` | WFDB `p_signal` |
| MIT-BIH | `mV` | WFDB `p_signal` |
| INCART | `mV` | WFDB `p_signal` |
| IKEM | `mV` | int16 × 4.88 µV/LSB ÷ 1000 |
| Brugada-HUCA | `mV` | WFDB `p_signal` |
| Chapman | `mV` | WFDB `p_signal` |
| PTB-XL 1.0.3 | `mV` | WFDB `p_signal` |

The chart now labels the y-axis as `Amplitude (<units>)` and uses the same unit
in hover values. ISP is normalised from `mkv` (microvolts) to mV before
display, so its amplitudes are comparable with the other datasets.

LUDB is per-lead min-max normalised to 1.0 mV peak-to-peak by the dataset; the
workbench displays that normalised amplitude, not absolute clinical amplitude.
INCART and other datasets retain their native offsets and amplitude ranges.

## Record browsing

The record control is a browse-and-search list, not a filename-only search
box. Selecting a database loads the first 50 records automatically; typing
filters the list and the page buttons move through the result set. The ◀/▶
buttons immediately left and right of the record box step to the previous or
next record without opening the dropdown. This makes large datasets such as
MIMIC-IV-ECG (800,035 records) and IKEM (98,130 records) usable without knowing
a record name in advance.

The diagnosis panel is behind a **Show diagnosis** toggle in the controls row
and is hidden by default. When enabled it opens as a fixed-size card at the top
right. The data-folder path is a small single line above the page title.

## Current API verification

```text
/api/dbs
  brugada 363, chapman 45,152, cpsc_2018 6,877, cpsc_2018_extra 3,453,
  georgia 10,344, ikem 98,130, incart 75, isp 475, ludb 200,
  mimic 800,035, mitdb 48, ptb 516, ptb-xl 21,837, ptb_local 549,
  ptbxl_local 43,597, st_petersburg_incart 74
```

Representative segment checks:

```text
ludb  data/11                    1 lead i, 500 Hz, mV
isp   train_data/1               1 lead i, 1000 Hz, mkv → mV
mitdb 100                        MLII, 360 Hz, mV
incart files/I01                 I, 257 Hz, mV
ikem  1                          V1, 500 Hz, mV (4096 samples)
mimic files/p.../48032220        II, 500 Hz, mV
brugada files/188981/188981      I, 100 Hz, mV
chapman WFDBRecords/01/010/JS00001  I, 500 Hz, mV
ptbxl_local records100/00000/00001_lr  I, 100 Hz, mV
```
