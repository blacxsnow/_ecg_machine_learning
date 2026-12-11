# Open Questions

> Generated from SQLite. Do not edit by hand: update the database through
> the Recording Agent or its CLI, then rebuild the projection.

- Generated at: 2026-12-09T03:17:33.397Z
- Database: `database/research.db`
- Schema version: 1
- Counts: {"artifacts": 113, "decisions": 5, "events": 244, "experiments": 3, "memory_entries": 22, "observations": 9}

## Does 500 Hz materially change the PCA reconstruction conclusions?

- Memory: `open_question.hz_100_vs_500` v1
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"project scope"}`

The existing population analysis is 100 Hz. A formal comparison must use the same cohort, folds, basis-fitting procedure, reconstruction metric and tolerance at both sampling rates. No such comparison has been run.

## Do paced recordings have systematically different reconstruction error?

- Memory: `open_question.paced_vs_nonpaced` v1
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"notebooks/archive/ptb_full_pca.ipynb"}`

One paced record (21522) was the worst exploratory reconstruction case. A formal paced-versus-non-paced analysis must define the cohort from SCP codes, match or adjust for confounders, and report uncertainty. No such analysis has been run.

## Which numerical-rank definition is scientifically appropriate?

- Memory: `open_question.rank_tolerance` v1
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"repository inspection"}`

The project needs a pre-specified tolerance or variance threshold for structural-rank claims, including whether quantisation noise should be modelled explicitly.
