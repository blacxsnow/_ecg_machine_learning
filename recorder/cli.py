"""Command-line interface for the Recording Agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable, Iterable

from recorder.agent import RecordingAgent
from recorder.config import Config
from recorder.errors import ConfigurationError, RecorderError
from recorder.validation import (
    ArtifactType,
    DecisionCategory,
    DecisionStatus,
    EventType,
    ExperimentStatus,
    KnowledgeType,
    ObservationType,
    TaskStatus,
)

ACTOR_CHOICES = [
    "RESEARCHER",
    "CODER_AGENT",
    "RECORDING_AGENT",
    "SYSTEM",
    "EXTERNAL_TOOL",
]


def _add_actor(
    parser: argparse.ArgumentParser,
    *,
    default_actor: str = "recording_agent",
    default_actor_type: str = "RECORDING_AGENT",
) -> None:
    parser.add_argument("--actor", default=default_actor)
    parser.add_argument("--actor-type", choices=ACTOR_CHOICES, default=default_actor_type)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m recorder",
        description="Record and retrieve ECG research history and project memory.",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--project-root", default=None, help="project root override")
    parser.add_argument("--database", default=None, help="database path override")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create the database and apply migrations")
    sub.add_parser("migrate", help="apply pending migrations")
    boot = sub.add_parser("bootstrap", help="import the current documented project state")
    boot.add_argument("--seed-id", default="initial-import-2026-12-09")
    sub.add_parser("config", help="show effective project and database configuration")

    sub.add_parser("status", help="show database and memory status")
    check = sub.add_parser("check", help="run integrity and artifact checks")
    check.add_argument("--no-artifacts", action="store_true")
    backup = sub.add_parser("backup", help="create a verified database backup")
    backup.add_argument("--output", default=None)
    export = sub.add_parser("export", help="export database tables to JSON")
    export.add_argument("--output", default=None)

    event = sub.add_parser("log-event", help="append a research event")
    event.add_argument("--event-type", required=True, choices=[item.value for item in EventType])
    event.add_argument("--description", required=True)
    event.add_argument("--entity-type", default=None)
    event.add_argument("--entity-id", default=None)
    event.add_argument("--action", default=None)
    event.add_argument("--payload-json", default=None)
    event.add_argument("--status", default="SUCCESS", choices=["SUCCESS", "FAILURE", "PARTIAL", "INFO"])
    _add_actor(event)

    decisions = sub.add_parser("decisions", help="decision records")
    decisions_sub = decisions.add_subparsers(dest="decisions_command", required=True)
    d_list = decisions_sub.add_parser("list")
    d_list.add_argument("--status", choices=[item.value for item in DecisionStatus], default=None)
    d_list.add_argument("--category", choices=[item.value for item in DecisionCategory], default=None)
    d_show = decisions_sub.add_parser("show")
    d_show.add_argument("decision_id", type=int)
    d_add = decisions_sub.add_parser("add")
    _decision_args(d_add, require_supersedes=False)
    d_sup = decisions_sub.add_parser("supersede")
    d_sup.add_argument("decision_id", type=int)
    _decision_args(d_sup, require_supersedes=True)

    hypotheses = sub.add_parser("hypotheses", help="hypothesis records")
    h_sub = hypotheses.add_subparsers(dest="hypotheses_command", required=True)
    h_list = h_sub.add_parser("list")
    h_list.add_argument("--status", default=None)
    h_add = h_sub.add_parser("add")
    h_add.add_argument("--statement", required=True)
    h_add.add_argument("--rationale", default=None)
    h_add.add_argument("--status", default="PROPOSED")
    h_add.add_argument("--proposed-by", default="researcher")
    h_add.add_argument("--supersedes", type=int, default=None)
    _add_actor(h_add, default_actor="researcher", default_actor_type="RESEARCHER")

    experiments = sub.add_parser("experiments", help="experiment records")
    e_sub = experiments.add_subparsers(dest="experiments_command", required=True)
    e_list = e_sub.add_parser("list")
    e_list.add_argument("--status", choices=[item.value for item in ExperimentStatus], default=None)
    e_show = e_sub.add_parser("show")
    e_show.add_argument("experiment_id", type=int)
    e_add = e_sub.add_parser("add")
    _experiment_args(e_add)
    e_approve = e_sub.add_parser("approve")
    e_approve.add_argument("experiment_id", type=int)
    e_approve.add_argument("--approved-by", default="researcher")
    _add_actor(e_approve, default_actor="researcher", default_actor_type="RESEARCHER")
    e_status = e_sub.add_parser("status")
    e_status.add_argument("experiment_id", type=int)
    e_status.add_argument("status", choices=[item.value for item in ExperimentStatus])
    e_status.add_argument("--result-summary", default=None)
    e_status.add_argument("--interpretation", default=None)
    e_status.add_argument("--limitations", default=None)
    e_status.add_argument("--reproducibility-json", default=None)
    _add_actor(e_status, default_actor="researcher", default_actor_type="RESEARCHER")
    e_result = e_sub.add_parser("result")
    e_result.add_argument("experiment_id", type=int)
    e_result.add_argument("--summary", required=True)
    e_result.add_argument("--metric", action="append", default=[], help="NAME=VALUE[:UNIT]")
    e_result.add_argument("--artifact-id", type=int, default=None)
    e_result.add_argument("--observation-type", choices=[item.value for item in ObservationType], default="STATISTICAL")
    e_result.add_argument("--confidence", type=float, default=None)
    e_result.add_argument("--run-id", default=None)
    _add_actor(e_result, default_actor="coder_agent", default_actor_type="CODER_AGENT")

    observations = sub.add_parser("observations", help="observation records")
    o_sub = observations.add_subparsers(dest="observations_command", required=True)
    o_add = o_sub.add_parser("add")
    o_add.add_argument("--description", required=True)
    o_add.add_argument("--observation-type", choices=[item.value for item in ObservationType], default="QUANTITATIVE")
    o_add.add_argument("--experiment-id", type=int, default=None)
    o_add.add_argument("--evidence-artifact-id", type=int, default=None)
    o_add.add_argument("--measurement-json", default=None)
    o_add.add_argument("--confidence", type=float, default=None)
    o_add.add_argument("--interpretation-status", default="PENDING")
    _add_actor(o_add)
    o_int = o_sub.add_parser("interpret")
    o_int.add_argument("observation_id", type=int)
    o_int.add_argument("status", choices=["ACCEPTED", "REJECTED", "SUPERSEDED"])
    _add_actor(o_int, default_actor="researcher", default_actor_type="RESEARCHER")

    tasks = sub.add_parser("tasks", help="task records")
    t_sub = tasks.add_subparsers(dest="tasks_command", required=True)
    t_add = t_sub.add_parser("add")
    t_add.add_argument("--title", required=True)
    t_add.add_argument("--description", required=True)
    t_add.add_argument("--assigned-agent", default="coder_agent")
    t_add.add_argument("--priority", type=int, default=0)
    t_add.add_argument("--experiment-id", type=int, default=None)
    t_add.add_argument("--parent-task-id", type=int, default=None)
    _add_actor(t_add)
    t_status = t_sub.add_parser("status")
    t_status.add_argument("task_id", type=int)
    t_status.add_argument("status", choices=[item.value for item in TaskStatus])
    t_status.add_argument("--result", default=None)
    t_status.add_argument("--error", default=None)
    _add_actor(t_status)
    t_list = t_sub.add_parser("list")
    t_list.add_argument("--status", default=None)

    memory = sub.add_parser("memory", help="project memory")
    m_sub = memory.add_subparsers(dest="memory_command", required=True)
    m_show = m_sub.add_parser("show")
    m_show.add_argument("--category", default=None)
    m_search = m_sub.add_parser("search")
    m_search.add_argument("query")
    m_search.add_argument("--limit", type=int, default=20)
    m_update = m_sub.add_parser("update")
    m_update.add_argument("memory_id", type=int)
    m_update.add_argument("--content", default=None)
    m_update.add_argument("--title", default=None)
    m_update.add_argument("--confidence", type=float, default=None)
    m_update.add_argument("--knowledge-type", choices=[item.value for item in KnowledgeType], default=None)
    m_update.add_argument("--reason", required=True)
    m_update.add_argument("--provenance-json", default=None)
    _add_actor(m_update, default_actor="researcher", default_actor_type="RESEARCHER")
    m_promote = m_sub.add_parser("promote")
    m_promote.add_argument("memory_id", type=int)
    m_promote.add_argument("--knowledge-type", required=True, choices=[item.value for item in KnowledgeType])
    m_promote.add_argument("--rationale", required=True)
    m_promote.add_argument("--confidence", type=float, default=None)
    _add_actor(m_promote, default_actor="researcher", default_actor_type="RESEARCHER")
    m_rebuild = m_sub.add_parser("rebuild")
    m_rebuild.add_argument("--yes", action="store_true")

    artifacts = sub.add_parser("artifacts", help="artifact registry")
    a_sub = artifacts.add_subparsers(dest="artifacts_command", required=True)
    a_list = a_sub.add_parser("list")
    a_list.add_argument("--status", default=None)
    a_register = a_sub.add_parser("register")
    a_register.add_argument("path")
    a_register.add_argument("--name", default=None)
    a_register.add_argument("--type", dest="artifact_type", choices=[item.value for item in ArtifactType], default="OTHER")
    a_register.add_argument("--description", default=None)
    a_register.add_argument("--experiment-id", type=int, default=None)
    a_register.add_argument("--task-id", type=int, default=None)
    a_register.add_argument("--metadata-json", default=None)
    _add_actor(a_register)
    a_verify = a_sub.add_parser("verify")
    a_verify.add_argument("--artifact-id", type=int, default=None)
    _add_actor(a_verify)

    datasets = sub.add_parser("datasets", help="dataset registry")
    ds_sub = datasets.add_subparsers(dest="datasets_command", required=True)
    ds_list = ds_sub.add_parser("list")
    ds_add = ds_sub.add_parser("add")
    ds_add.add_argument("--name", required=True)
    ds_add.add_argument("--version", required=True)
    ds_add.add_argument("--path", required=True)
    ds_add.add_argument("--manifest", default=None)
    ds_add.add_argument("--source", default=None)
    ds_add.add_argument("--license", default=None)
    _add_actor(ds_add)

    runs = sub.add_parser("agent-runs", help="agent execution records")
    r_sub = runs.add_subparsers(dest="agent_runs_command", required=True)
    r_start = r_sub.add_parser("start")
    r_start.add_argument("--agent-name", required=True)
    r_start.add_argument("--input-summary", required=True)
    r_start.add_argument("--task-id", type=int, default=None)
    r_start.add_argument("--run-id", default=None)
    _add_actor(r_start)
    r_finish = r_sub.add_parser("finish")
    r_finish.add_argument("run_id")
    r_finish.add_argument("--status", default="COMPLETED", choices=["COMPLETED", "FAILED", "ABANDONED"])
    r_finish.add_argument("--output-summary", default=None)
    r_finish.add_argument("--error", default=None)
    _add_actor(r_finish)
    r_list = r_sub.add_parser("list")

    history = sub.add_parser("history", help="entity history")
    history.add_argument("--entity-type", required=True)
    history.add_argument("--entity-id", required=True)

    context = sub.add_parser("context", help="retrieve a context bundle")
    context.add_argument("--task", default=None)
    context.add_argument("--experiment-id", type=int, default=None)
    context.add_argument("--decision-id", type=int, default=None)
    context.add_argument("--limit", type=int, default=20)

    link = sub.add_parser("link", help="link two records")
    link.add_argument("--source-type", required=True)
    link.add_argument("--source-id", required=True)
    link.add_argument("--target-type", required=True)
    link.add_argument("--target-id", required=True)
    link.add_argument("--relation", required=True)
    _add_actor(link)

    return parser


def _decision_args(parser: argparse.ArgumentParser, *, require_supersedes: bool) -> None:
    parser.add_argument("--title", required=True)
    parser.add_argument("--category", required=True, choices=[item.value for item in DecisionCategory])
    parser.add_argument("--decision", required=True)
    parser.add_argument("--rationale", required=True)
    parser.add_argument("--alternatives", default=None)
    parser.add_argument("--evidence", default=None)
    parser.add_argument("--status", default="ACTIVE", choices=[item.value for item in DecisionStatus])
    parser.add_argument("--decided-by", default="researcher")
    parser.add_argument("--experiment-id", type=int, default=None)
    if require_supersedes:
        _add_actor(parser, default_actor="researcher", default_actor_type="RESEARCHER")
    else:
        _add_actor(parser, default_actor="researcher", default_actor_type="RESEARCHER")


def _experiment_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--name", required=True)
    parser.add_argument("--objective", required=True)
    parser.add_argument("--methodology", required=True)
    parser.add_argument("--hypothesis", default=None)
    parser.add_argument("--hypothesis-id", type=int, default=None)
    parser.add_argument("--null-hypothesis", default=None)
    parser.add_argument("--dataset", default=None)
    parser.add_argument("--dataset-id", type=int, default=None)
    parser.add_argument("--cohort-definition", default=None)
    parser.add_argument("--independent-variables", default=None)
    parser.add_argument("--dependent-variables", default=None)
    parser.add_argument("--controlled-variables", default=None)
    parser.add_argument("--inclusion-criteria", default=None)
    parser.add_argument("--exclusion-criteria", default=None)
    parser.add_argument("--status", default="PLANNED", choices=["PLANNED", "APPROVED"])
    parser.add_argument("--reproducibility-json", default=None)
    _add_actor(parser, default_actor="researcher", default_actor_type="RESEARCHER")


def _json_value(value: str | None) -> Any:
    if value is None:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON: {exc}") from exc


def _parse_metrics(values: Iterable[str]) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for value in values:
        if "=" not in value:
            raise ValueError(f"metric must be NAME=VALUE[:UNIT]: {value}")
        name, rest = value.split("=", 1)
        unit = None
        if ":" in rest:
            rest, unit = rest.rsplit(":", 1)
        metrics.append({"name": name, "value": float(rest), "unit": unit})
    return metrics


def _rows(rows: Iterable[Any]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


def _print_table(rows: Iterable[dict[str, Any]], columns: Iterable[str]) -> None:
    rows = list(rows)
    columns = list(columns)
    if not rows:
        print("(no records)")
        return
    widths = {column: len(column) for column in columns}
    for row in rows:
        for column in columns:
            widths[column] = min(
                48, max(widths[column], len(str(row.get(column, ""))))
            )
    print("  ".join(column.ljust(widths[column]) for column in columns))
    print("  ".join("-" * widths[column] for column in columns))
    for row in rows:
        print(
            "  ".join(
                str(row.get(column, ""))[: widths[column]].ljust(widths[column])
                for column in columns
            )
        )


def _emit(args: argparse.Namespace, value: Any, human: Callable[[Any], None] | None = None) -> None:
    if args.json:
        print(json.dumps(value, indent=2, sort_keys=True, default=str))
    elif human is not None:
        human(value)
    else:
        print(json.dumps(value, indent=2, sort_keys=True, default=str))


def _list_decisions(agent: RecordingAgent, status: str | None, category: str | None) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if category:
        clauses.append("category = ?")
        params.append(category)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with agent.db.read() as connection:
        return _rows(
            connection.execute(
                "SELECT decision_id, title, category, status, decided_by, created_at "
                "FROM decisions" + where + " ORDER BY decision_id",
                params,
            )
        )


def _run(args: argparse.Namespace) -> int:
    config = Config.resolve(project_root=args.project_root, database_path=args.database)

    if args.command == "config":
        _emit(args, config.effective(), lambda value: print(json.dumps(value, indent=2, sort_keys=True)))
        return 0

    agent = RecordingAgent(config)

    if args.command == "init":
        _emit(args, agent.initialize(), lambda value: print(json.dumps(value, indent=2)))
        return 0

    if args.command == "migrate":
        _emit(args, agent.migrate(), lambda value: print(json.dumps(value, indent=2)))
        return 0

    if not config.database_path.is_file():
        print(
            f"Database not found: {config.database_path}\nRun: python -m recorder init",
            file=sys.stderr,
        )
        return 2

    if args.command == "bootstrap":
        from recorder.bootstrap import bootstrap

        value = bootstrap(agent, seed_id=args.seed_id)
        _emit(args, value, lambda result: print(json.dumps(result, indent=2, sort_keys=True)))
        return 0

    if args.command == "status":
        value = agent.status()
        _emit(args, value, lambda result: print(
            f"Database: {result['database']}\n"
            f"Schema version: {result['schema_version']}\n"
            f"Integrity: {'ok' if result['integrity']['ok'] else 'FAILED'}\n"
            f"Counts: {json.dumps(result['counts'], sort_keys=True)}"
        ))
        return 0

    if args.command == "check":
        value = agent.check(verify_artifacts=not args.no_artifacts)
        _emit(args, value, lambda result: print(
            f"Integrity: {'ok' if result['integrity']['ok'] else 'FAILED'}\n"
            f"Inconsistencies: {len(result['inconsistencies'])}\n"
            f"Artifact issues: {sum(1 for item in result['artifacts'] if not item['ok'])}"
        ))
        return 0 if value["ok"] else 1

    if args.command == "backup":
        path = agent.backup(args.output)
        _emit(args, {"path": str(path)}, lambda value: print(value["path"]))
        return 0

    if args.command == "export":
        value = agent.export(args.output)
        if args.output:
            _emit(args, {"output": args.output, "schema_version": value["schema_version"]})
        else:
            _emit(args, value)
        return 0

    if args.command == "log-event":
        event_id = agent.record_event(
            args.event_type,
            description=args.description,
            actor=args.actor,
            actor_type=args.actor_type,
            entity_type=args.entity_type,
            entity_id=args.entity_id,
            action=args.action,
            payload=_json_value(args.payload_json),
            status=args.status,
        )
        _emit(args, {"event_id": event_id}, lambda value: print(value["event_id"]))
        return 0

    if args.command == "decisions":
        if args.decisions_command == "list":
            rows = _list_decisions(agent, args.status, args.category)
            _emit(args, rows, lambda value: _print_table(value, ["decision_id", "title", "category", "status", "decided_by"]))
            return 0
        if args.decisions_command == "show":
            value = agent.get_decision_history(args.decision_id)
            _emit(args, value, lambda result: print(
                json.dumps(result["decision"], indent=2, sort_keys=True, default=str)
                + "\n\nChain: "
                + " -> ".join(str(row["decision_id"]) for row in result["chain"])
            ))
            return 0
        if args.decisions_command in {"add", "supersede"}:
            supersedes = args.decision_id if args.decisions_command == "supersede" else None
            value = agent.record_decision(
                title=args.title,
                category=args.category,
                decision=args.decision,
                rationale=args.rationale,
                alternatives_considered=args.alternatives,
                evidence=args.evidence,
                status=args.status,
                decided_by=args.decided_by,
                supersedes_decision_id=supersedes,
                related_experiment_id=args.experiment_id,
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0

    if args.command == "hypotheses":
        if args.hypotheses_command == "list":
            with agent.db.read() as connection:
                rows = _rows(connection.execute("SELECT * FROM hypotheses ORDER BY hypothesis_id"))
            _emit(args, rows, lambda value: _print_table(value, ["hypothesis_id", "statement", "status", "proposed_by"]))
            return 0
        value = agent.record_hypothesis(
            statement=args.statement,
            rationale=args.rationale,
            status=args.status,
            proposed_by=args.proposed_by,
            supersedes_hypothesis_id=args.supersedes,
            actor=args.actor,
            actor_type=args.actor_type,
        )
        _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
        return 0

    if args.command == "experiments":
        if args.experiments_command == "list":
            with agent.db.read() as connection:
                if args.status:
                    rows = _rows(connection.execute(
                        "SELECT experiment_id, name, status, dataset, created_at "
                        "FROM experiments WHERE status = ? ORDER BY experiment_id",
                        (args.status,),
                    ))
                else:
                    rows = _rows(connection.execute(
                        "SELECT experiment_id, name, status, dataset, created_at "
                        "FROM experiments ORDER BY experiment_id"
                    ))
            _emit(args, rows, lambda value: _print_table(value, ["experiment_id", "name", "status", "dataset"]))
            return 0
        if args.experiments_command == "show":
            value = agent.get_experiment_history(args.experiment_id)
            _emit(args, value, lambda result: print(
                json.dumps(result["experiment"], indent=2, sort_keys=True, default=str)
                + f"\n\nObservations: {len(result['observations'])} | "
                f"Metrics: {len(result['metrics'])} | Artifacts: {len(result['artifacts'])}"
            ))
            return 0
        if args.experiments_command == "add":
            value = agent.record_experiment(
                name=args.name,
                objective=args.objective,
                methodology=args.methodology,
                hypothesis=args.hypothesis,
                hypothesis_id=args.hypothesis_id,
                null_hypothesis=args.null_hypothesis,
                dataset=args.dataset,
                dataset_id=args.dataset_id,
                cohort_definition=args.cohort_definition,
                independent_variables=args.independent_variables,
                dependent_variables=args.dependent_variables,
                controlled_variables=args.controlled_variables,
                inclusion_criteria=args.inclusion_criteria,
                exclusion_criteria=args.exclusion_criteria,
                status=args.status,
                reproducibility_metadata=_json_value(args.reproducibility_json),
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        if args.experiments_command == "approve":
            value = agent.approve_experiment(
                args.experiment_id,
                approved_by=args.approved_by,
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        if args.experiments_command == "status":
            value = agent.update_experiment_status(
                args.experiment_id,
                args.status,
                result_summary=args.result_summary,
                interpretation=args.interpretation,
                limitations=args.limitations,
                reproducibility_metadata=_json_value(args.reproducibility_json),
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        if args.experiments_command == "result":
            value = agent.record_result(
                args.experiment_id,
                summary=args.summary,
                metrics=_parse_metrics(args.metric),
                artifact_id=args.artifact_id,
                observation_type=args.observation_type,
                confidence=args.confidence,
                actor=args.actor,
                actor_type=args.actor_type,
                run_id=args.run_id,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0

    if args.command == "observations":
        if args.observations_command == "add":
            value = agent.record_observation(
                description=args.description,
                observation_type=args.observation_type,
                experiment_id=args.experiment_id,
                measurement=_json_value(args.measurement_json),
                evidence_artifact_id=args.evidence_artifact_id,
                confidence=args.confidence,
                interpretation_status=args.interpretation_status,
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        value = agent.set_observation_interpretation(
            args.observation_id,
            args.status,
            actor=args.actor,
            actor_type=args.actor_type,
        )
        _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
        return 0

    if args.command == "tasks":
        if args.tasks_command == "list":
            with agent.db.read() as connection:
                params: list[Any] = []
                where = ""
                if args.status:
                    where = " WHERE status = ?"
                    params.append(args.status)
                rows = _rows(connection.execute(
                    "SELECT task_id, title, status, assigned_agent, priority "
                    "FROM tasks" + where + " ORDER BY task_id",
                    params,
                ))
            _emit(args, rows, lambda value: _print_table(value, ["task_id", "title", "status", "assigned_agent", "priority"]))
            return 0
        if args.tasks_command == "add":
            value = agent.record_task(
                title=args.title,
                description=args.description,
                assigned_agent=args.assigned_agent,
                priority=args.priority,
                related_experiment_id=args.experiment_id,
                parent_task_id=args.parent_task_id,
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        value = agent.update_task_status(
            args.task_id,
            args.status,
            result=args.result,
            error=args.error,
            actor=args.actor,
            actor_type=args.actor_type,
        )
        _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
        return 0

    if args.command == "memory":
        if args.memory_command == "show":
            with agent.db.read() as connection:
                rows = _rows(agent.memory.list_active(connection, category=args.category))
            _emit(args, rows, lambda value: _print_table(value, ["memory_id", "memory_key", "category", "knowledge_type", "status", "title"]))
            return 0
        if args.memory_command == "search":
            rows = agent.retrieve_memory(args.query, limit=args.limit)
            _emit(args, rows, lambda value: _print_table(value, ["entity_type", "entity_id", "title", "snippet", "score"]))
            return 0
        if args.memory_command == "update":
            value = agent.update_memory(
                args.memory_id,
                content=args.content,
                title=args.title,
                confidence=args.confidence,
                knowledge_type=args.knowledge_type,
                change_reason=args.reason,
                provenance=_json_value(args.provenance_json),
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        if args.memory_command == "promote":
            value = agent.promote_memory(
                args.memory_id,
                knowledge_type=args.knowledge_type,
                rationale=args.rationale,
                confidence=args.confidence,
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        if not args.yes:
            print("Refusing to rebuild memory without --yes", file=sys.stderr)
            return 2
        paths = agent.rebuild_memory()
        _emit(args, {"files": [str(path) for path in paths]}, lambda value: print("\n".join(value["files"])))
        return 0

    if args.command == "artifacts":
        if args.artifacts_command == "list":
            with agent.db.read() as connection:
                rows = _rows(agent.artifacts.list(connection, status=args.status))
            _emit(args, rows, lambda value: _print_table(value, ["artifact_id", "name", "artifact_type", "status", "path"]))
            return 0
        if args.artifacts_command == "register":
            value = agent.register_artifact(
                args.path,
                name=args.name or Path(args.path).name,
                artifact_type=args.artifact_type,
                description=args.description,
                related_experiment_id=args.experiment_id,
                related_task_id=args.task_id,
                metadata=_json_value(args.metadata_json),
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        results = agent.verify_artifacts(artifact_id=args.artifact_id)
        _emit(args, results, lambda value: _print_table(value, ["artifact_id", "path", "status", "ok"]))
        return 0 if all(item["ok"] for item in results) else 1

    if args.command == "datasets":
        if args.datasets_command == "list":
            with agent.db.read() as connection:
                rows = _rows(connection.execute("SELECT * FROM datasets ORDER BY dataset_id"))
            _emit(args, rows, lambda value: _print_table(value, ["dataset_id", "name", "version", "path"]))
            return 0
        value = agent.record_dataset(
            name=args.name,
            version=args.version,
            path=args.path,
            checksum_manifest_path=args.manifest,
            source=args.source,
            license=args.license,
            actor=args.actor,
            actor_type=args.actor_type,
        )
        _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
        return 0

    if args.command == "agent-runs":
        if args.agent_runs_command == "list":
            with agent.db.read() as connection:
                rows = _rows(connection.execute("SELECT * FROM agent_runs ORDER BY started_at DESC"))
            _emit(args, rows, lambda value: _print_table(value, ["run_id", "agent_name", "status", "started_at", "finished_at"]))
            return 0
        if args.agent_runs_command == "start":
            value = agent.record_agent_run(
                agent_name=args.agent_name,
                input_summary=args.input_summary,
                task_id=args.task_id,
                run_id=args.run_id,
                actor=args.actor,
                actor_type=args.actor_type,
            )
            _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
            return 0
        value = agent.finish_agent_run(
            args.run_id,
            status=args.status,
            output_summary=args.output_summary,
            error=args.error,
            actor=args.actor,
            actor_type=args.actor_type,
        )
        _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
        return 0

    if args.command == "history":
        value = agent.get_history(args.entity_type, args.entity_id)
        _emit(args, value, lambda result: print(json.dumps(result, indent=2, default=str)))
        return 0

    if args.command == "context":
        value = agent.get_context(
            task=args.task,
            experiment_id=args.experiment_id,
            decision_id=args.decision_id,
            limit=args.limit,
        )
        _emit(
            args,
            value,
            lambda result: print(agent.retriever.context_as_markdown(result)),
        )
        return 0

    if args.command == "link":
        value = agent.link_records(
            source_type=args.source_type,
            source_id=args.source_id,
            target_type=args.target_type,
            target_id=args.target_id,
            relation=args.relation,
            actor=args.actor,
            actor_type=args.actor_type,
        )
        _emit(args, value, lambda result: print(json.dumps(result, indent=2)))
        return 0

    raise RecorderError(f"Unhandled command: {args.command}")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    raw = list(sys.argv[1:] if argv is None else argv)
    # Allow --json after the subcommand as well as before it.
    json_requested = "--json" in raw
    raw = [item for item in raw if item != "--json"]
    args = parser.parse_args(raw)
    if json_requested:
        args.json = True
    try:
        return _run(args)
    except ConfigurationError as exc:
        print(f"CONFIGURATION ERROR: {exc}", file=sys.stderr)
        return 2
    except (RecorderError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
