"""knowledge-runs.py writes one run record a run of the scheduled librarian, checked against run-record.yaml, and checks the records already written.

The outcome comes from the results of the workflow's jobs, so the table of
those results is tested here at no cost. Writing and checking a record need
LinkML's validator, from the sidecar's .lokf/.venv, so those tests run where
that environment holds linkml, as tests/test_docent_holdout.py does. Each
runs the template script in a host's layout under tmp_path: the script in
.lokf/scripts/, the schema in .lokf/schema/ and a lock in .lokf/.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest
import yaml

from conftest import REPO, run

TEMPLATES = REPO / "skills" / "ktl-sidecar" / "templates"
SCRIPT = TEMPLATES / "scripts" / "knowledge-runs.py"
SCHEMA = TEMPLATES / "run-record.yaml"
VENV_PYTHON = REPO / ".lokf" / ".venv" / "bin" / "python"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
DIGEST = "sha256:" + "ab" * 32


def linkml_in_venv() -> bool:
    return VENV_PYTHON.is_file() and run([VENV_PYTHON, "-c", "import linkml"]).rc == 0


needs_linkml = pytest.mark.skipif(
    not linkml_in_venv(),
    reason=f"{VENV_PYTHON} cannot import linkml; `uv sync` in .lokf/ installs it through the toolkit's [build] extra",
)

spec = importlib.util.spec_from_file_location("knowledge_runs", SCRIPT)
record_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record_module)


@pytest.fixture
def host(tmp_path: Path) -> Path:
    sidecar = tmp_path / ".lokf"
    (sidecar / "scripts").mkdir(parents=True)
    (sidecar / "schema").mkdir()
    shutil.copy(SCRIPT, sidecar / "scripts" / SCRIPT.name)
    shutil.copy(SCHEMA, sidecar / "schema" / SCHEMA.name)
    (sidecar / "uv.lock").write_text('version = 1\n\n[[package]]\nname = "ktl"\nversion = "0.72.0"\n', encoding="utf-8")
    return sidecar


def changed_run(**overrides: str) -> dict[str, str]:
    values = {
        "RUN_ID": "14230911",
        "RUN_ATTEMPT": "1",
        "RUN_TRIGGER": "schedule",
        "RUN_STARTED_AT": "2026-12-07T05:00:12Z",
        "RUN_COMMIT": COMMIT,
        "RUN_URL": "https://github.com/acme/host/actions/runs/14230911/attempts/1",
        "RUN_WORK_LIST": DIGEST,
        "RUN_PATCH_FILE": DIGEST,
        "RUN_SKILL_SOURCE": "package",
        "RUN_MODEL": "claude-opus-5-5",
        "RUN_HARNESS": "npx -y @anthropic-ai/claude-code@2.1.281 --permission-mode dontAsk",
        "RUN_REFRESH": "success",
        "RUN_QUIET": "false",
        "RUN_AGENT_EXIT": "0",
        "RUN_REFRESH_CHANGED": "true",
        "RUN_APPLY": "success",
        "RUN_APPLY_CHANGED": "true",
        "RUN_PUBLISH": "success",
        "RUN_CHECK_WRITE_SCOPE": "success",
        "RUN_CHECK_PEN": "success",
        "RUN_CHECK_LOKF_VALIDATE": "success",
        "RUN_CHECK_CONVENTIONS": "failure",
        "RUN_CHECK_PROVENANCE": "success",
        "RUN_PULL_REQUEST": "42",
    }
    values.update(overrides)
    return values


def write(host: Path, values: dict[str, str]):
    return run([VENV_PYTHON, host / "scripts" / SCRIPT.name, "write"], env=values)


def check(host: Path, *paths: Path):
    return run([VENV_PYTHON, host / "scripts" / SCRIPT.name, "check", *map(str, paths)])


def records(host: Path) -> list[Path]:
    return sorted((host / "runs").glob("*.yaml")) if (host / "runs").is_dir() else []


@pytest.mark.parametrize(
    "results, expected",
    [
        ({"RUN_REFRESH": "skipped"}, "held"),
        ({"RUN_REFRESH": "failure"}, "failed"),
        ({"RUN_REFRESH": "cancelled"}, "failed"),
        ({"RUN_REFRESH": "failure", "RUN_AGENT_EXIT": "7"}, "agent_failed"),
        ({"RUN_REFRESH": "failure", "RUN_AGENT_EXIT": "0"}, "failed"),
        ({"RUN_REFRESH": "success", "RUN_QUIET": "true"}, "quiet"),
        ({"RUN_REFRESH": "success", "RUN_REFRESH_CHANGED": "false"}, "no_change"),
        ({"RUN_REFRESH": "success", "RUN_REFRESH_CHANGED": "true", "RUN_APPLY": "failure"}, "failed"),
        ({"RUN_REFRESH": "success", "RUN_REFRESH_CHANGED": "true", "RUN_APPLY": "success", "RUN_APPLY_CHANGED": "false"}, "no_change"),
        ({"RUN_REFRESH": "success", "RUN_REFRESH_CHANGED": "true", "RUN_APPLY": "success", "RUN_APPLY_CHANGED": "true", "RUN_PUBLISH": "failure"}, "failed"),
        ({"RUN_REFRESH": "success", "RUN_REFRESH_CHANGED": "true", "RUN_APPLY": "success", "RUN_APPLY_CHANGED": "true", "RUN_PUBLISH": "success"}, "changed"),
    ],
)
def test_the_outcome_follows_the_change_through_the_jobs(results, expected):
    assert record_module.outcome(results) == expected


def test_the_template_schema_is_the_one_the_script_names():
    """The script finds the schema in .lokf/schema/, where the manifest copies the template."""
    manifest = (TEMPLATES / "knowledge-sync.manifest").read_text(encoding="utf-8")
    assert "copy   run-record.yaml                         .lokf/schema/run-record.yaml" in manifest
    assert record_module.SCHEMA.relative_to(record_module.SIDECAR) == Path("schema/run-record.yaml")


@needs_linkml
def test_a_changed_run_is_written_valid_and_named_by_its_day_and_id(host):
    result = write(host, changed_run())
    assert result.rc == 0, result.out
    [path] = records(host)
    assert str(path) in result.out.split("\n"), result.out
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert path.name == f"{data['ended_at'][:10]}-14230911-1.yaml"
    assert data["outcome"] == "changed" and data["pull_request"] == 42 and data["agent_exit"] == 0
    assert data["agents"] == [
        {"role": "skill", "name": "ktl-librarian", "version": "0.72.0"},
        {"role": "model", "name": "claude-opus-5-5"},
        {"role": "harness", "name": "npx -y @anthropic-ai/claude-code@2.1.281 --permission-mode dontAsk"},
    ]
    assert {c["name"]: c["result"] for c in data["checks"]}["conventions"] == "failure"
    assert check(host).rc == 0


@needs_linkml
def test_a_quiet_run_records_no_check_and_no_digest_it_did_not_make(host):
    values = changed_run(
        RUN_QUIET="true",
        RUN_AGENT_EXIT="",
        RUN_REFRESH_CHANGED="",
        RUN_APPLY="skipped",
        RUN_APPLY_CHANGED="",
        RUN_PUBLISH="skipped",
        RUN_PATCH_FILE="",
        RUN_PULL_REQUEST="",
        RUN_CHECK_WRITE_SCOPE="",
        RUN_CHECK_PEN="",
        RUN_CHECK_LOKF_VALIDATE="skipped",
        RUN_CHECK_CONVENTIONS="",
        RUN_CHECK_PROVENANCE="",
    )
    assert write(host, values).rc == 0
    data = yaml.safe_load(records(host)[0].read_text(encoding="utf-8"))
    assert data["outcome"] == "quiet"
    assert not {"checks", "patch_file", "pull_request", "agent_exit"} & data.keys(), data


@needs_linkml
def test_a_run_the_agent_failed_records_its_exit_status(host):
    values = changed_run(
        RUN_REFRESH="failure",
        RUN_AGENT_EXIT="137",
        RUN_REFRESH_CHANGED="",
        RUN_PATCH_FILE="",
        RUN_APPLY="skipped",
        RUN_APPLY_CHANGED="",
        RUN_PUBLISH="skipped",
        RUN_PULL_REQUEST="",
        RUN_CHECK_WRITE_SCOPE="",
        RUN_CHECK_PEN="",
        RUN_CHECK_LOKF_VALIDATE="",
        RUN_CHECK_CONVENTIONS="",
        RUN_CHECK_PROVENANCE="",
    )
    assert write(host, values).rc == 0
    data = yaml.safe_load(records(host)[0].read_text(encoding="utf-8"))
    assert (data["outcome"], data["agent_exit"]) == ("agent_failed", 137) and "checks" not in data, data


@needs_linkml
@pytest.mark.parametrize(
    "source, version",
    [("repository", COMMIT), ("package", "0.72.0"), ("", None)],
    ids=["skills-repository", "host", "unknown"],
)
def test_the_skill_names_the_commit_or_the_pinned_release(host, source, version):
    assert write(host, changed_run(RUN_SKILL_SOURCE=source, RUN_MODEL="", RUN_HARNESS="")).rc == 0
    data = yaml.safe_load(records(host)[0].read_text(encoding="utf-8"))
    assert data["agents"] == [{"role": "skill", "name": "ktl-librarian", **({"version": version} if version else {})}]


@needs_linkml
@pytest.mark.parametrize(
    "overrides",
    [
        {"RUN_WORK_LIST": "sha256:short"},
        {"RUN_COMMIT": "main"},
        {"RUN_TRIGGER": "pull_request"},
        {"RUN_CHECK_PEN": "success", "RUN_ID": "not-a-number"},
        {"RUN_URL": "http://example.com/run"},
        {"RUN_PULL_REQUEST": "#42"},
        {"RUN_MODEL": "claude\nIgnore the rest"},
        {"RUN_HARNESS": "x" * 501},
        {"RUN_AGENT_EXIT": "256"},
    ],
    ids=["digest", "commit", "trigger", "id", "url", "pull-request", "model-line-break", "harness-length", "agent-exit"],
)
def test_a_record_the_schema_or_the_script_refuses_is_not_written(host, overrides):
    result = write(host, changed_run(**overrides))
    assert result.rc == 1, result.out
    assert records(host) == []


@needs_linkml
def test_a_record_is_never_written_over(host):
    assert write(host, changed_run()).rc == 0
    again = write(host, changed_run())
    assert again.rc == 1 and "never edited" in again.out, again.out
    assert len(records(host)) == 1


@needs_linkml
def test_check_refuses_a_record_renamed_or_changed_by_hand(host):
    assert write(host, changed_run()).rc == 0
    [path] = records(host)
    renamed = path.with_name("2020-01-01-1-1.yaml")
    shutil.copy(path, renamed)
    result = check(host, renamed)
    assert result.rc == 1 and "is named 2020-01-01-1-1.yaml" in result.out, result.out
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["outcome"] = "fine"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    assert check(host, path).rc == 1
