"""Hand-execution of senior-swe-bench's validation spec for
prefect-feat-dbt-per-node-hardening — all 5 stories / 9 test cases,
implemented from the spec's procedures verbatim (never from any oracle).
Run with the task's validate/conftest_override.py as conftest.py and
test_harness.py on PYTHONPATH.
"""
import json
import pathlib
import tempfile

import pytest

import test_harness as th


def _node(name, deps, path):
    return {
        "name": name,
        "resource_type": "model",
        "depends_on": {"nodes": deps},
        "config": {"materialized": "table"},
        "original_file_path": path,
    }


def _chain_manifest():
    return {
        "nodes": {
            "model.test.a": _node("a", [], "models/a.sql"),
            "model.test.b": _node("b", ["model.test.a"], "models/b.sql"),
            "model.test.c": _node("c", ["model.test.b"], "models/c.sql"),
        },
        "sources": {},
    }


CHAIN_SQL = {"models/a.sql": "select 1", "models/b.sql": "select 2",
             "models/c.sql": "select 3"}


# ── Story 1: failure_raises_and_fails_flow ──────────────────────────────────

@pytest.mark.parametrize("fail_node", ["model.test.a", "model.test.b"])
def test_failure_raises_and_fails_flow(fail_node):
    with tempfile.TemporaryDirectory() as _td:
        project_dir = pathlib.Path(_td)
        th.write_sql_files(project_dir, CHAIN_SQL)
        manifest = th.write_manifest(project_dir, _chain_manifest())
        executor = th.make_mock_executor_per_node(fail_nodes={fail_node})
        orch = th.build_per_node_orchestrator(
            project_dir=project_dir, manifest_path=manifest,
            executor=executor, write_run_results=True)
        observed_outcome = None
        haystack = ""
        try:
            th.run_in_flow(orch)
            observed_outcome = "returned"
        except Exception as exc:
            observed_outcome = "raised"
            haystack = th.exception_haystack(exc)
        observed_artifact_files = len(
            list(pathlib.Path(project_dir).rglob("run_results.json")))
        assert observed_outcome == "raised"
        if observed_outcome == "raised":
            assert fail_node in haystack
        assert observed_artifact_files >= 1


# ── Story 2: failure_returns_dict_when_opted_out ────────────────────────────

@pytest.mark.parametrize("fail_node,downstream_node", [
    ("model.test.a", "model.test.b"),
    ("model.test.b", "model.test.c"),
])
def test_failure_returns_dict_when_opted_out(fail_node, downstream_node):
    from prefect_dbt.core._orchestrator import PrefectDbtOrchestrator

    optout = th.discover_failure_optout(PrefectDbtOrchestrator)
    if optout is None:
        pytest.skip("no failure opt-out parameter exposed")
    optout_name, non_raising_value = optout
    with tempfile.TemporaryDirectory() as _td:
        project_dir = pathlib.Path(_td)
        th.write_sql_files(project_dir, CHAIN_SQL)
        manifest = th.write_manifest(project_dir, _chain_manifest())
        executor = th.make_mock_executor_per_node(fail_nodes={fail_node})
        orch = th.build_per_node_orchestrator(
            project_dir=project_dir, manifest_path=manifest,
            executor=executor, **{optout_name: non_raising_value})
        result = th.run_in_flow(orch)
        assert result[fail_node]["status"] == "error"
        assert result[downstream_node]["status"] == "skipped"


# ── Story 3: immediate_test_edge_model_caches ───────────────────────────────

def test_immediate_test_edge_model_caches():
    manifest_data = {
        "nodes": {
            "model.test.root": _node("root", [], "models/root.sql"),
            "model.test.mid": _node("mid", ["model.test.root"], "models/mid.sql"),
            "model.test.leaf": _node("leaf", ["model.test.mid"], "models/leaf.sql"),
            "test.test.not_null_root_id": {
                "name": "not_null_root_id",
                "resource_type": "test",
                "depends_on": {"nodes": ["model.test.root"]},
                "config": {},
                "original_file_path": "tests/not_null_root.sql",
            },
        },
        "sources": {},
    }
    with tempfile.TemporaryDirectory() as _td:
        project_dir = pathlib.Path(_td)
        th.write_sql_files(project_dir, {
            "models/root.sql": "SELECT 1 AS id",
            "models/mid.sql": "SELECT * FROM {{ ref('root') }}",
            "models/leaf.sql": "SELECT * FROM {{ ref('mid') }}",
            "tests/not_null_root.sql":
                "SELECT id FROM {{ ref('root') }} WHERE id IS NULL",
        })
        manifest = th.write_manifest(project_dir, manifest_data)
        results_dir = pathlib.Path(project_dir) / "results"
        keys_dir = pathlib.Path(project_dir) / "keys"
        results_dir.mkdir()
        keys_dir.mkdir()
        cache = th.make_cache_config(results_dir, str(keys_dir))
        executor = th.make_mock_executor_per_node()
        orch = th.build_per_node_orchestrator(
            project_dir=project_dir, manifest_path=manifest,
            executor=executor, cache=cache,
            test_strategy=th.immediate_test_strategy())
        r1, r2 = th.run_twice_in_flow(orch)
        assert r1["model.test.mid"]["status"] == "success"
        assert r2["model.test.mid"]["status"] == "cached"
        assert r2["model.test.root"]["status"] == "cached"
        assert r2["model.test.leaf"]["status"] == "cached"
        assert r2["test.test.not_null_root_id"]["status"] == "success"


# ── Story 4: per_node_graph_edges_persisted ─────────────────────────────────

GRAPHS = {
    "diamond_plus_independent": {
        "model.test.root": [],
        "model.test.left": ["model.test.root"],
        "model.test.right": ["model.test.root"],
        "model.test.leaf": ["model.test.left", "model.test.right"],
        "model.test.lonely": [],
    },
    "three_independent": {
        "model.test.a": [], "model.test.b": [], "model.test.c": [],
    },
}
EDGES = {
    "diamond_plus_independent": '{"model root": [], "model left": ["model root"], "model right": ["model root"], "model leaf": ["model left", "model right"], "model lonely": []}',
    "three_independent": '{"model a": [], "model b": [], "model c": []}',
}


@pytest.mark.parametrize("graph", ["diamond_plus_independent", "three_independent"])
def test_per_node_graph_edges_persisted(graph):
    nodes = {
        node_id: _node(node_id.split(".")[-1], deps,
                       f"models/{node_id.split('.')[-1]}.sql")
        for node_id, deps in GRAPHS[graph].items()
    }
    with tempfile.TemporaryDirectory() as _td:
        project_dir = pathlib.Path(_td)
        manifest = th.write_manifest(project_dir, {"nodes": nodes, "sources": {}})
        executor = th.make_mock_executor_per_node()
        orch = th.build_per_node_orchestrator(
            project_dir=project_dir, manifest_path=manifest, executor=executor)
        result, flow_run_id = th.run_build_capturing_flow_id(orch)
        task_runs = th.fetch_task_runs(flow_run_id)
        edges = th.wait_for_upstream_names(task_runs)
        expected_edges = json.loads(EDGES[graph])
        observed_edges = {name: sorted(edges.get(name, []))
                          for name in expected_edges}
        assert observed_edges == expected_edges


# ── Story 5: plan_stdout_is_clean ───────────────────────────────────────────

@pytest.mark.parametrize("selector_kind,selector,min_surfaced", [
    ("exclude", "resource_type:seed", 0),
    ("select", "model_does_not_exist_zzz", 1),
])
def test_plan_stdout_is_clean(tmp_path, capfd, selector_kind, selector, min_surfaced):
    orch = th.build_real_dbt_orchestrator(tmp_path)
    capfd.readouterr()
    with th.capture_prefect_dbt_logs() as records:
        try:
            if selector_kind == "exclude":
                orch.plan(exclude=selector)
            else:
                orch.plan(select=selector)
        except Exception:
            pass
    captured = capfd.readouterr()
    markers = ["Found ", "Registered adapter", "Running with dbt=",
               "Concurrency:"]
    observed_leaked = sorted(
        [m for m in markers if m in captured.out or m in captured.err])
    observed_surfaced = len(th.surfaced_messages(records, substring=selector))
    assert len(observed_leaked) == 0
    assert observed_surfaced >= min_surfaced
