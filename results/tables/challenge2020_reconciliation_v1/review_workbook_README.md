# Manual review workbook — 357 conflicting duplicate groups

These files are prepared for manual adjudication. No group has been approved or
reintegrated. The original annotations and signal paths are preserved.

| Bucket | Groups | File |
|---|---:|---|
| compatible (non-PTB-XL) | 184 | `review_workbook_compatible.csv` |
| hierarchical (non-PTB-XL) | 158 | `review_workbook_hierarchical.csv` |
| alternative (non-PTB-XL) | 1 | `review_workbook_alternative.csv` |
| PTB-XL official resolution | 14 | `review_workbook_ptbxl_official.csv` |
| contradictory | 0 | `review_workbook_contradictory.csv` |
| unknown | 0 | `review_workbook_unknown.csv` |

## Review rules

A union is approved only when every retained diagnosis is independently supported
as a valid positive annotation for the same recording. Do not infer that an omitted
diagnosis is negative. Do not approve a union merely because the diagnoses can
coexist clinically. Alternative rhythm interpretations must not be unioned.

## Columns

- `original_annotations`: per-record original label abbreviations.
- `original_snomed_by_record`: per-record original SNOMED codes.
- `shared_snomed`, `union_snomed`, `differing_snomed`: original code sets.
- `candidate_composite` / `candidate_composite_names`: rule-based candidate codes
  and mapped names; not an approval.
- `waveform_reference`: relative signal path under the Challenge dataset root.
- `review_decision`: record one of `approve_union`, `keep_original`, `exclude`, `unresolved`.
- `approved_composite_labels`: explicit codes/abbreviations if approved.
- `reviewer`, `review_date`, `reviewer_notes`: adjudication provenance.
- `ptbxl_*`: official SCP consensus, mapped SNOMED, training-space subset,
  unscored preserved labels, mapping confidence and status (PTB-XL groups only).

For the 14 PTB-XL groups, `ptbxl_official_resolution.csv` is the authoritative
mapping table; the workbook repeats the key fields for review convenience.

The full checklist is repeated in the `review_checklist` column.
