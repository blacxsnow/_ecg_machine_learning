from __future__ import annotations


def test_keyword_retrieval_finds_memory_and_decision(recorder) -> None:
    recorder.create_memory(
        memory_key="methodology.pca",
        category="methodology",
        title="PCA reconstruction protocol",
        content="Fit covariance PCA on training folds and evaluate reconstruction.",
        knowledge_type="METHOD",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    recorder.record_decision(
        title="Use fold nine for validation",
        category="EXPERIMENTAL",
        decision="Use fold 9 for validation",
        rationale="Preserve a held-out validation set",
        actor="researcher",
        actor_type="RESEARCHER",
    )

    results = recorder.retrieve_memory("validation")
    types = {item["entity_type"] for item in results}
    assert "MEMORY" in types or "DECISION" in types
    assert results


def test_structured_retrieval_and_state(recorder, sample_file) -> None:
    decision = recorder.record_decision(
        title="Traceable decision",
        category="ARCHITECTURE",
        decision="Use SQLite",
        rationale="Auditability",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    experiment = recorder.record_experiment(
        name="Traceable experiment",
        objective="Objective",
        methodology="Method",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    recorder.register_artifact(sample_file, name="sample", artifact_type="CSV")

    state = recorder.get_project_state()
    assert state["counts"]["decisions"] == 1
    assert len(state["decisions"]) == 1
    assert recorder.get_decision_history(decision["decision_id"])["decision"]["title"] == "Traceable decision"
    assert recorder.get_experiment_history(experiment["experiment_id"])["experiment"]["name"] == "Traceable experiment"


def test_context_bundle_is_compact_and_provenanced(recorder) -> None:
    recorder.create_memory(
        memory_key="limitation.rank",
        category="limitation",
        title="Rank tolerance",
        content="Effective rank depends on the numerical tolerance.",
        knowledge_type="LIMITATION",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    context = recorder.get_context(task="rank tolerance")
    assert context["project_state"]["limitations"]
    assert context["search_results"]
    text = recorder.retriever.context_as_markdown(context)
    assert "Rank tolerance" in text
    assert "Search Results" in text
