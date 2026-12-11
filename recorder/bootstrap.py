"""Idempotent import of the currently known project state.

Nothing in this module invents a historical experiment or promotes an
exploratory notebook result to a finding.  Imported observations are explicitly
provisional and retain notebook/cell provenance.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from recorder.agent import RecordingAgent
from recorder.config import Config
from recorder.errors import ConflictError
from recorder.validation import ActorType, EventType

SEED_ID = "initial-import-2026-12-09"
PROVISIONAL_NOTE = (
    "Imported from an exploratory notebook on 2026-12-09. "
    "Not researcher-confirmed and not promoted to a finding."
)


def _exists(agent: RecordingAgent, sql: str, params: tuple[Any, ...]) -> bool:
    with agent.db.read() as connection:
        return connection.execute(sql, params).fetchone() is not None


def _memory_exists(agent: RecordingAgent, key: str) -> bool:
    return _exists(
        agent,
        "SELECT 1 FROM memory_entries WHERE memory_key = ? AND status = 'ACTIVE'",
        (key,),
    )


def _decision_exists(agent: RecordingAgent, title: str) -> bool:
    return _exists(agent, "SELECT 1 FROM decisions WHERE title = ?", (title,))


def _observation_exists(agent: RecordingAgent, description: str) -> bool:
    return _exists(agent, "SELECT 1 FROM observations WHERE description = ?", (description,))


def _register_artifact(agent: RecordingAgent, path: Path, name: str, artifact_type: str, description: str) -> int:
    result = agent.register_artifact(
        path,
        name=name,
        artifact_type=artifact_type,
        description=description,
        actor="bootstrap",
        actor_type=ActorType.RECORDING_AGENT,
    )
    return int(result["artifact_id"])


def _create_memory(agent: RecordingAgent, **kwargs: Any) -> dict[str, Any]:
    if _memory_exists(agent, kwargs["memory_key"]):
        return {"skipped": True}
    return agent.create_memory(**kwargs)


def _record_observation(agent: RecordingAgent, **kwargs: Any) -> dict[str, Any]:
    if _observation_exists(agent, kwargs["description"]):
        with agent.db.read() as connection:
            row = connection.execute(
                "SELECT observation_id FROM observations WHERE description = ?",
                (kwargs["description"],),
            ).fetchone()
        return {"observation_id": int(row["observation_id"]), "skipped": True}
    return agent.record_observation(**kwargs)


def bootstrap(agent: RecordingAgent, *, seed_id: str = SEED_ID) -> dict[str, Any]:
    """Seed the database with documented, provisional project state."""

    completed = _exists(
        agent,
        "SELECT 1 FROM events WHERE event_type = 'SYSTEM_EVENT' "
        "AND action = 'bootstrap_seed_complete' AND payload_json LIKE ?",
        (f"%{seed_id}%",),
    )
    if completed:
        return {"status": "already_seeded", "seed_id": seed_id}

    with agent.db.transaction() as connection:
        agent.events.append(
            connection,
            EventType.SYSTEM_EVENT,
            "bootstrap",
            ActorType.RECORDING_AGENT,
            action="bootstrap_seed_start",
            description="Started initial project-state import",
            payload={"seed_id": seed_id, "provisional": True},
        )

    project_root = agent.config.project_root
    notebook_dir = project_root / "notebooks" / "archive"
    plot_dir = project_root / "results" / "figures" / "archive"

    # ------------------------------------------------------------------
    # Datasets
    # ------------------------------------------------------------------
    ptbxl_dir = project_root / "datasets" / (
        "ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"
    )
    mitbih_dir = project_root / "datasets" / "mit-bih-arrhythmia-database-1.0.0"

    ptbxl_id = None
    if ptbxl_dir.is_dir():
        result = agent.record_dataset(
            name="PTB-XL",
            version="1.0.3",
            path=ptbxl_dir.relative_to(project_root).as_posix(),
            checksum_manifest_path=(
                ptbxl_dir / "SHA256SUMS.txt"
                if (ptbxl_dir / "SHA256SUMS.txt").is_file()
                else None
            ),
            source="PhysioNet PTB-XL 1.0.3",
            license="See dataset LICENSE.txt",
            metadata={"records": 21799, "sampling_rates_hz": [100, 500]},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        )
        ptbxl_id = int(result["dataset_id"])

    mitbih_id = None
    if mitbih_dir.is_dir():
        result = agent.record_dataset(
            name="MIT-BIH Arrhythmia Database",
            version="1.0.0",
            path=mitbih_dir.relative_to(project_root).as_posix(),
            source="PhysioNet MIT-BIH Arrhythmia Database 1.0.0",
            license="See dataset distribution terms",
            metadata={"sampling_rate_hz": 360, "leads": ["MLII", "V5"]},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        )
        mitbih_id = int(result["dataset_id"])

    # ------------------------------------------------------------------
    # Archived notebooks and plots as hashed artifacts
    # ------------------------------------------------------------------
    artifact_ids: dict[str, int] = {}
    for notebook in sorted(notebook_dir.glob("*.ipynb")):
        empty = notebook.stat().st_size == 0
        artifact_ids[notebook.name] = _register_artifact(
            agent,
            notebook,
            notebook.name,
            "NOTEBOOK",
            "Archived exploratory notebook"
            + (" (empty file)" if empty else ""),
        )
    for plot in sorted(plot_dir.glob("*.png")):
        artifact_ids[plot.name] = _register_artifact(
            agent,
            plot,
            plot.name,
            "PLOT",
            "Plot generated by an archived exploratory notebook",
        )

    # ------------------------------------------------------------------
    # Decisions actually made during this infrastructure task
    # ------------------------------------------------------------------
    decisions = [
        dict(
            title="Adopt SQLite as historical source of truth",
            category="ARCHITECTURE",
            decision=(
                "Adopt three layers: a SQLite append-only research history, "
                "curated persistent project memory, and a Recording Agent that "
                "maintains the relationship between them."
            ),
            rationale=(
                "The project needs durable, auditable records of decisions, "
                "experiments, observations, artifacts and memory revisions."
            ),
            evidence="User task specification, 2026-12-09.",
        ),
        dict(
            title="Use Polars rather than pandas for new analysis code",
            category="SOFTWARE",
            decision="Use Polars for new tabular analysis and metadata handling.",
            rationale=(
                "User instruction; most recent exploratory code already uses Polars."
            ),
            evidence="Session instruction, 2026-12-09.",
        ),
        dict(
            title="Use the medresearch Conda environment",
            category="INFRASTRUCTURE",
            decision="Run analysis and tests in the medresearch Conda environment.",
            rationale=(
                "The environment contains Python 3.11, WFDB, Polars, pytest and "
                "the scientific stack used by the notebooks."
            ),
            evidence="Session instruction, 2026-12-09.",
        ),
        dict(
            title="Do not implement new ECG experiments during infrastructure work",
            category="EXPERIMENTAL",
            decision=(
                "Infrastructure work must not add new ECG scientific experiments; "
                "only existing exploratory code may be reorganised."
            ),
            rationale="Separates engineering changes from scientific evidence.",
            evidence="User task specification, 2026-12-09.",
        ),
        dict(
            title="Treat imported notebook outputs as provisional observations",
            category="SCIENTIFIC",
            decision=(
                "Import existing notebook outputs as OBSERVATION records with "
                "provenance; do not create retrospective experiments or findings."
            ),
            rationale=(
                "The notebooks are exploratory, some are defective, and no formal "
                "protocol or researcher interpretation exists."
            ),
            evidence="Repository inspection and user instruction, 2026-12-09.",
        ),
    ]
    for item in decisions:
        if not _decision_exists(agent, item["title"]):
            agent.record_decision(
                **item,
                actor="researcher",
                actor_type="RESEARCHER",
            )

    # ------------------------------------------------------------------
    # Observations with explicit provenance
    # ------------------------------------------------------------------
    calibration_obs = _record_observation(
        agent,
        description=(
            "MIT-BIH record 100 sample 100, channel 0: physical voltage derived "
            "from digital value, gain and baseline matches WFDB p_signal."
        ),
        observation_type="TECHNICAL",
        measurement={
            "record": "100",
            "sample_index": 100,
            "channel": 0,
            "digital_value": 958,
            "adc_gain": 200.0,
            "baseline": 1024,
            "physical_mv": -0.33,
            "difference_mv": 0.0,
        },
        evidence_artifact_id=artifact_ids.get("mit-bih.ipynb"),
        confidence=1.0,
        actor="bootstrap",
        actor_type="RECORDING_AGENT",
    )

    limb_obs = _record_observation(
        agent,
        description=(
            "PTB-XL record 1: digital limb-lead identities hold to quantisation "
            "resolution (maximum absolute residual 1.0-1.5 counts)."
        ),
        observation_type="QUANTITATIVE",
        measurement={
            "record": 1,
            "digital_residuals": {
                "III": {"max": 1.0, "rmse": 0.4950},
                "aVR": {"max": 1.0, "rmse": 0.4514},
                "aVL": {"max": 1.5, "rmse": 0.4957},
                "aVF": {"max": 1.5, "rmse": 0.5094},
            },
            "unit": "ADC counts",
        },
        evidence_artifact_id=artifact_ids.get("ptb_pca_study.ipynb"),
        confidence=0.9,
        actor="bootstrap",
        actor_type="RECORDING_AGENT",
    )

    single_record_obs = _record_observation(
        agent,
        description=(
            "PTB-XL record 1 at 100 Hz: covariance PCA eigenvalues and explained "
            "variance were computed for one recording. This is a single-record "
            "observation, not a population finding."
        ),
        observation_type="STATISTICAL",
        measurement={
            "record": 1,
            "fs_hz": 100,
            "n_samples": 1000,
            "n_leads": 12,
            "covariance_eigenvalues": [
                0.07107557775259,
                0.05318850182916,
                0.008573981926154,
                0.003055893735445,
                0.002232784865618,
                0.0005150569741409,
                0.0002867984146608,
                0.0001536743241990,
                0.0000001193611811980,
                0.0000001003970847474,
                0.0000001002015231431,
                0.00000007966669667469,
            ],
            "explained_variance_ratio": [
                0.511031,
                0.382424,
                0.061647,
                0.021972,
            ],
            "np_matrix_rank_centred_data": 12,
            "note": (
                "The default matrix_rank tolerance reports rank 12 despite a very "
                "small spectral tail; effective rank depends on an explicit tolerance."
            ),
        },
        evidence_artifact_id=artifact_ids.get("ptb_pca_study.ipynb"),
        confidence=0.5,
        actor="bootstrap",
        actor_type="RECORDING_AGENT",
    )

    population_obs = _record_observation(
        agent,
        description=(
            "PTB-XL 100 Hz population covariance PCA from exploratory notebook: "
            "training folds 1-8 (n=17418), validation fold 9; k=8 reconstruction "
            "pooled RMSE about 0.95 uV. Not a formally approved experiment."
        ),
        observation_type="STATISTICAL",
        measurement={
            "fs_hz": 100,
            "train_folds": [1, 2, 3, 4, 5, 6, 7, 8],
            "validation_fold": 9,
            "n_train_recordings": 17418,
            "n_validation_recordings": 2183,
            "covariance_eigenvalues": [
                0.2559822240811,
                0.2080921667510,
                0.06655603194088,
                0.02706560745861,
                0.02377632745441,
                0.01811590445033,
                0.01467167893145,
                0.01350520742145,
                0.000007250424930926,
                0.000004008621374682,
                0.000002075541697768,
                0.000001210773407014,
            ],
            "k8_pooled_rmse_uV": {
                "covariance": 0.9469389151897091,
                "correlation": 0.9515884431830097,
            },
            "note": (
                "The notebook used a training-derived basis and centred each "
                "recording independently. It did not record an approved protocol."
            ),
        },
        evidence_artifact_id=artifact_ids.get("ptb_full_pca.ipynb"),
        confidence=0.5,
        actor="bootstrap",
        actor_type="RECORDING_AGENT",
    )

    paced_obs = _record_observation(
        agent,
        description=(
            "PTB-XL ECG 21522 (patient 9941, SCP code PACE=100) was the worst "
            "validation reconstruction case in the exploratory 100 Hz PCA run. "
            "This is a single hypothesis-generating observation about a paced record."
        ),
        observation_type="UNEXPECTED",
        measurement={
            "ecg_id": 21522,
            "patient_id": 9941,
            "strat_fold": 9,
            "scp_codes": {"PACE": 100.0},
            "report": "schrittmacher ekg 4.46",
            "k8_patient_mean_rmse_uV": {
                "covariance": 40.67884,
                "correlation": 40.86044,
            },
        },
        evidence_artifact_id=artifact_ids.get("ptb_full_pca.ipynb"),
        confidence=0.4,
        actor="bootstrap",
        actor_type="RECORDING_AGENT",
    )

    defect_obs = _record_observation(
        agent,
        description=(
            "The corr_covar_pca notebook's final reconstruction RMSE is invalid "
            "as an ECG result: later cells overwrite the ECG arrays with a small "
            "synthetic example before the RMSE is computed."
        ),
        observation_type="NEGATIVE",
        measurement={
            "notebook": "corr_covar_pca.ipynb",
            "reported_rmse": {"covariance": 0.12487780240056329, "correlation": 0.14769995068902755},
            "reason": "variable leakage from synthetic demonstration data",
        },
        evidence_artifact_id=artifact_ids.get("corr_covar_pca.ipynb"),
        confidence=1.0,
        actor="bootstrap",
        actor_type="RECORDING_AGENT",
    )

    # ------------------------------------------------------------------
    # Curated memory entries
    # ------------------------------------------------------------------
    provenance_base = {"seed_id": seed_id, "imported": True, "note": PROVISIONAL_NOTE}
    source_obs_event = lambda result: result.get("event_id")  # noqa: E731

    memory_entries = [
        dict(
            memory_key="objective.primary",
            category="objective",
            title="Primary project objective",
            content=(
                "Develop independent proficiency in the mathematical, statistical "
                "and computational foundations of machine learning through "
                "progressively more sophisticated experiments using standard ECG "
                "datasets. Initial scope: MIT-BIH, classical signal processing, "
                "statistical feature extraction, classical supervised ML and "
                "independent algorithm implementations. Long-term scope: PTB-XL, "
                "neural networks, ECG foundation models, transfer learning and "
                "clinical robustness."
            ),
            knowledge_type="DEFINITION",
            confidence=1.0,
            provenance={**provenance_base, "source": "initialize.md"},
            actor="researcher",
            actor_type="RESEARCHER",
        ),
        dict(
            memory_key="methodology.ptbxl_folds",
            category="methodology",
            title="PTB-XL exploratory fold convention",
            content=(
                "The exploratory notebooks use stratified folds 1-8 for training, "
                "fold 9 for validation and fold 10 as a held-out test set, at "
                "100 Hz unless stated otherwise. This is a notebook convention, "
                "not an approved experiment protocol."
            ),
            knowledge_type="METHOD",
            confidence=0.8,
            provenance={
                **provenance_base,
                "source": "notebooks/archive/ptb_full_pca.ipynb",
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="mathematical_foundation.limb_rank",
            category="mathematical_foundation",
            title="Limb leads have rank two under the standard definitions",
            content=(
                "For ideal limb leads, III = II - I, aVR = -(I + II)/2, "
                "aVL = I - II/2 and aVF = II - I/2. Therefore the six frontal "
                "leads lie in a two-dimensional subspace. Empirical residuals are "
                "expected to be limited by quantisation and measurement error."
            ),
            knowledge_type="DEFINITION",
            confidence=1.0,
            provenance={
                **provenance_base,
                "source": [
                    "notebooks/archive/synthetic_limbs.ipynb",
                    "notebooks/archive/ptb_pca_study.ipynb",
                ],
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="mathematical_foundation.pca_svd",
            category="mathematical_foundation",
            title="Covariance PCA and SVD reconstruction identities",
            content=(
                "For a centred matrix X with n samples, the sample covariance is "
                "C = X^T X / (n - 1). Eigenvalues of C equal squared singular "
                "values divided by (n - 1). The best rank-k approximation in the "
                "Frobenius norm is the truncated SVD, with error "
                "sqrt(sum_{j>k} s_j^2). Covariance and correlation PCA differ by "
                "whether variables are standardised before decomposition."
            ),
            knowledge_type="DEFINITION",
            confidence=1.0,
            provenance={
                **provenance_base,
                "source": [
                    "notebooks/archive/svd.ipynb",
                    "notebooks/archive/basics_pca.ipynb",
                ],
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="observation.ptbxl_single_record_pca",
            category="scientific_understanding",
            title="Single-record PTB-XL PCA spectrum",
            content=(
                "For PTB-XL record 1 at 100 Hz, the first two covariance PCs "
                "explain about 89.3% of variance and the first three about 95.5%. "
                "The remaining spectrum has a very small tail. This is one record, "
                "not a population result."
            ),
            knowledge_type="OBSERVATION",
            confidence=0.5,
            source_event_id=source_obs_event(single_record_obs),
            provenance={
                **provenance_base,
                "observation_id": single_record_obs["observation_id"],
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="observation.ptbxl_population_pca_100hz",
            category="scientific_understanding",
            title="Exploratory PTB-XL 100 Hz population PCA reconstruction",
            content=(
                "In the exploratory notebook, covariance PCA fitted on folds 1-8 "
                "and evaluated on fold 9 gave k=8 pooled reconstruction RMSE of "
                "about 0.947 uV (covariance) and 0.952 uV (correlation). The "
                "covariance spectrum has eight components above a clear gap and a "
                "tail around 1e-6. These are provisional observations: the "
                "protocol was exploratory and has not been formally approved."
            ),
            knowledge_type="OBSERVATION",
            confidence=0.5,
            source_event_id=source_obs_event(population_obs),
            provenance={
                **provenance_base,
                "observation_id": population_obs["observation_id"],
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="observation.ptbxl_paced_record_21522",
            category="scientific_understanding",
            title="Paced ECG 21522 was the worst exploratory reconstruction case",
            content=(
                "PTB-XL ECG 21522 (patient 9941, SCP code PACE=100) had the "
                "largest patient-level k=8 reconstruction error in the exploratory "
                "validation run (about 40.7 uV mean RMSE). A single paced record "
                "does not establish a paced-versus-non-paced effect."
            ),
            knowledge_type="OBSERVATION",
            confidence=0.4,
            source_event_id=source_obs_event(paced_obs),
            provenance={
                **provenance_base,
                "observation_id": paced_obs["observation_id"],
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="limitation.corr_covar_notebook",
            category="limitation",
            title="Historical corr_covar_pca reconstruction output is invalid",
            content=(
                "The final RMSE printed by corr_covar_pca.ipynb must not be cited "
                "as an ECG result. Later cells replace the ECG variables with a "
                "synthetic example before reconstruction and RMSE computation."
            ),
            knowledge_type="LIMITATION",
            confidence=1.0,
            source_event_id=source_obs_event(defect_obs),
            provenance={
                **provenance_base,
                "observation_id": defect_obs["observation_id"],
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="limitation.numerical_rank",
            category="limitation",
            title="Effective rank depends on an explicit tolerance",
            content=(
                "The PTB-XL covariance eigenvalue tail is non-zero at the 1e-6 "
                "scale. np.linalg.matrix_rank with its default tolerance reports "
                "rank 12, while an effective-rank analysis may retain 8 components. "
                "Any rank claim must state the tolerance or variance threshold."
            ),
            knowledge_type="LIMITATION",
            confidence=1.0,
            provenance={
                **provenance_base,
                "source": [
                    "notebooks/archive/ptb_pca_study.ipynb",
                    "notebooks/archive/ptb_full_pca.ipynb",
                ],
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="limitation.archived_notebooks",
            category="limitation",
            title="Archived notebooks are not the canonical implementation",
            content=(
                "The notebooks were moved to notebooks/archive without editing. "
                "Some use cwd-relative paths, ptb_full_pca imports a missing "
                "lib.ptblx_plot and calls an undefined load_, and two notebooks "
                "are empty. Use ecg_ml/ and experiments/ for runnable code."
            ),
            knowledge_type="LIMITATION",
            confidence=1.0,
            provenance={**provenance_base, "source": "notebooks/README.md"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="limitation.imported_observations",
            category="limitation",
            title="Imported notebook outputs are provisional",
            content=(
                "All scientific observations imported on 2026-12-09 come from "
                "exploratory notebooks. They have not been reproduced under an "
                "approved protocol or interpreted by the researcher, and must not "
                "be treated as established findings."
            ),
            knowledge_type="LIMITATION",
            confidence=1.0,
            provenance={**provenance_base, "source": "import policy"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="open_question.hz_100_vs_500",
            category="open_question",
            title="Does 500 Hz materially change the PCA reconstruction conclusions?",
            content=(
                "The existing population analysis is 100 Hz. A formal comparison "
                "must use the same cohort, folds, basis-fitting procedure, "
                "reconstruction metric and tolerance at both sampling rates. No "
                "such comparison has been run."
            ),
            knowledge_type="OPEN_QUESTION",
            confidence=None,
            provenance={**provenance_base, "source": "project scope"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="open_question.paced_vs_nonpaced",
            category="open_question",
            title="Do paced recordings have systematically different reconstruction error?",
            content=(
                "One paced record (21522) was the worst exploratory reconstruction "
                "case. A formal paced-versus-non-paced analysis must define the "
                "cohort from SCP codes, match or adjust for confounders, and "
                "report uncertainty. No such analysis has been run."
            ),
            knowledge_type="OPEN_QUESTION",
            confidence=None,
            provenance={
                **provenance_base,
                "source": "notebooks/archive/ptb_full_pca.ipynb",
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="open_question.rank_tolerance",
            category="open_question",
            title="Which numerical-rank definition is scientifically appropriate?",
            content=(
                "The project needs a pre-specified tolerance or variance threshold "
                "for structural-rank claims, including whether quantisation noise "
                "should be modelled explicitly."
            ),
            knowledge_type="OPEN_QUESTION",
            confidence=None,
            provenance={**provenance_base, "source": "repository inspection"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="project_status.initial",
            category="project_status",
            title="Infrastructure initialised; experiments remain exploratory",
            content=(
                "The SQLite research database, Recording Agent and persistent "
                "memory were initialised on 2026-12-09. Existing notebooks were "
                "archived and their reusable code was extracted into ecg_ml/. "
                "No formal experiment has been designed or approved, and no "
                "finding has been established."
            ),
            knowledge_type="OBSERVATION",
            confidence=1.0,
            provenance={**provenance_base, "source": "bootstrap"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="next_experiment.define_protocol",
            category="next_experiment",
            title="Define a formal protocol before the next ECG experiment",
            content=(
                "The next scientific step requires a researcher-defined protocol "
                "with objective, hypothesis, cohort, folds, sampling rates, "
                "metrics, tolerances and stopping rules. This planning note is "
                "not an approved experiment."
            ),
            knowledge_type="ASSUMPTION",
            confidence=None,
            provenance={**provenance_base, "source": "bootstrap"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="dataset.ptbxl",
            category="dataset",
            title="PTB-XL 1.0.3",
            content=(
                "PTB-XL 1.0.3 is present under datasets/ with 21,799 records, "
                "100 Hz and 500 Hz WFDB signals, metadata CSV and bundled SHA256SUMS. "
                "The dataset directory is excluded from Git."
            ),
            knowledge_type="OBSERVATION",
            confidence=1.0,
            provenance={
                **provenance_base,
                "source": "datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3",
                "dataset_id": ptbxl_id,
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="dataset.mitbih",
            category="dataset",
            title="MIT-BIH Arrhythmia Database 1.0.0",
            content=(
                "MIT-BIH Arrhythmia Database 1.0.0 is present under datasets/ at "
                "360 Hz with two leads (MLII and V5) and WFDB annotations. The "
                "dataset directory is excluded from Git."
            ),
            knowledge_type="OBSERVATION",
            confidence=1.0,
            provenance={
                **provenance_base,
                "source": "datasets/mit-bih-arrhythmia-database-1.0.0",
                "dataset_id": mitbih_id,
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="artifact_reference.notebooks",
            category="artifact_reference",
            title="Archived notebooks and plots",
            content=(
                "The 11 original notebooks and 7 plots are registered as hashed "
                "artifacts. The notebooks are historical records; see "
                "notebooks/README.md for defects and canonical module mappings."
            ),
            knowledge_type="OBSERVATION",
            confidence=1.0,
            provenance={
                **provenance_base,
                "artifact_ids": {name: identifier for name, identifier in artifact_ids.items()},
            },
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="decision.recording_architecture",
            category="decision",
            title="Recording architecture",
            content=(
                "SQLite is the historical source of truth; memory is its curated "
                "knowledge representation; the Recording Agent maintains the "
                "relationship between them. Historical records are superseded, "
                "not overwritten."
            ),
            knowledge_type="DECISION",
            confidence=1.0,
            provenance={**provenance_base, "source": "user task specification"},
            actor="researcher",
            actor_type="RESEARCHER",
        ),
        dict(
            memory_key="convention.polars",
            category="convention",
            title="Use Polars for new tabular code",
            content=(
                "New analysis code uses Polars for metadata and result tables; "
                "pandas is not a required dependency."
            ),
            knowledge_type="METHOD",
            confidence=1.0,
            provenance={**provenance_base, "source": "user instruction"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
        dict(
            memory_key="convention.conda_medresearch",
            category="convention",
            title="Run in the medresearch Conda environment",
            content=(
                "Use `conda run -n medresearch` (or activate medresearch) for "
                "analysis and tests. The recorder itself is standard-library only."
            ),
            knowledge_type="METHOD",
            confidence=1.0,
            provenance={**provenance_base, "source": "user instruction"},
            actor="bootstrap",
            actor_type="RECORDING_AGENT",
        ),
    ]

    for entry in memory_entries:
        try:
            _create_memory(agent, **entry)
        except ConflictError:
            # A partially completed prior import may have created the key.
            continue

    agent.memory.render()

    with agent.db.transaction() as connection:
        agent.events.append(
            connection,
            EventType.SYSTEM_EVENT,
            "bootstrap",
            ActorType.RECORDING_AGENT,
            action="bootstrap_seed_complete",
            description="Completed initial project-state import",
            payload={
                "seed_id": seed_id,
                "provisional": True,
                "artifact_count": len(artifact_ids),
                "observation_ids": [
                    calibration_obs["observation_id"],
                    limb_obs["observation_id"],
                    single_record_obs["observation_id"],
                    population_obs["observation_id"],
                    paced_obs["observation_id"],
                    defect_obs["observation_id"],
                ],
                "active_memory_entries": sum(
                    1 for entry in memory_entries if _memory_exists(agent, entry["memory_key"])
                ),
            },
        )

    return {
        "status": "seeded",
        "seed_id": seed_id,
        "artifact_count": len(artifact_ids),
        "observation_ids": [
            calibration_obs["observation_id"],
            limb_obs["observation_id"],
            single_record_obs["observation_id"],
            population_obs["observation_id"],
            paced_obs["observation_id"],
            defect_obs["observation_id"],
        ],
        "memory_keys": [entry["memory_key"] for entry in memory_entries],
    }


def main() -> int:
    agent = RecordingAgent(Config.from_env())
    result = bootstrap(agent)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0
