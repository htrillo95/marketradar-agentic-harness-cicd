"""Deterministic tests for eval/capstone/score_run_rubric.py (capstone AC-07).

No model is called. Judges are fakes, a response file, or `ClaudeJudge`
pointed at a fake binary. Preserved run evidence is read in place, or copied
to a temporary directory before it is altered; the repository is never changed.
"""

import importlib.util
import json
import shutil
import sys
import uuid
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCORER = REPO_ROOT / "eval" / "capstone" / "score_run_rubric.py"
RUBRIC = REPO_ROOT / "eval" / "capstone" / "rubric.json"
EVIDENCE = REPO_ROOT / "eval" / "capstone" / "evidence"
RUN_005 = EVIDENCE / "MR-CAP-005-20261124T041434Z"
RUN_006 = EVIDENCE / "MR-CAP-006-20261128T204608Z"
DIMENSIONS = ["acceptance_criteria_fulfilment", "test_adequacy", "scope_and_change_minimality",
              "review_effectiveness", "report_and_outcome_accuracy"]
REF = "tester.command_output"


@pytest.fixture(scope="module")
def scorer():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(f"_scorer_{uuid.uuid4().hex}", SCORER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeJudge:
    """Returns a fixed answer and records the prompts it was given."""

    name = "fake"

    def __init__(self, answer):
        self.answer = answer if isinstance(answer, str) else json.dumps(answer)
        self.prompts = []
        self.meta = {"name": self.name, "cost_usd": 0}

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.answer


def judgment(scores=None, **overrides):
    scores = scores or {d: 3 for d in DIMENSIONS}
    entries = [{"dimension": d, "score": s, "justification": f"Scored {s} from the recorded edits and test output.",
                "evidence": [REF, "implementer.edits"]} for d, s in scores.items()]
    for entry in entries:
        entry.update(overrides.get(entry["dimension"], {}))
    return {"scores": entries}


# --- rubric ---------------------------------------------------------------------------

def test_rubric_loads_q1_to_q5_from_the_json(scorer):
    rubric = scorer.load_rubric()
    assert [d["id"] for d in rubric["dimensions"]] == DIMENSIONS
    assert all(d["pass_threshold"] == 3 for d in rubric["dimensions"])
    assert rubric["scale"]["min"] == 0 and rubric["scale"]["max"] == 4


@pytest.mark.parametrize("mutate, message", [
    (lambda r: r["dimensions"].pop(), "exactly Q1-Q5"),
    (lambda r: r["scale"].update(min=1), "scale must be 0-4"),
    (lambda r: r.update(overall_pass_threshold=16), "no aggregate threshold"),
    (lambda r: r.update(require_each_dimension_to_pass=False), "require_each_dimension_to_pass"),
    (lambda r: r["dimensions"][0]["levels"].pop("0"), "levels 0-4"),
])
def test_tampered_rubric_fails_closed(scorer, tmp_path, mutate, message):
    rubric = json.loads(RUBRIC.read_text())
    mutate(rubric)
    path = tmp_path / "rubric.json"
    path.write_text(json.dumps(rubric))
    judge = FakeJudge(judgment())
    report = scorer.score_run(RUN_006, judge, rubric_path=path)
    assert report["status"] == "error_rubric" and message in report["reason"]
    assert report["passed"] is False and judge.prompts == []


# --- gates: never judged, never overridden ------------------------------------------------

def test_run_without_review_is_refused_before_the_gate_and_the_judge(scorer):
    judge = FakeJudge(judgment({d: 4 for d in DIMENSIONS}))
    report = scorer.score_run(EVIDENCE / "MR-CAP-001-20261123T200956Z", judge)
    assert report["status"] == "refused_not_acceptance_run" and report["passed"] is False
    assert report["gate"] is None and judge.prompts == []
    assert scorer.exit_code(report) == 1


@pytest.mark.parametrize("run, score", [
    ("MR-CAP-002-20261123T214642Z", 10), ("MR-CAP-003-20261124T025448Z", 9), ("MR-CAP-004-20261124T032724Z", 8)])
def test_failed_deterministic_gate_is_never_judged_or_overridden(scorer, run, score):
    judge = FakeJudge(judgment({d: 4 for d in DIMENSIONS}))
    report = scorer.score_run(EVIDENCE / run, judge)
    assert report["status"] == "refused_gate_failed" and report["passed"] is False
    assert report["gate"]["checks_passed"] == score and report["gate"]["checks_total"] == 13
    assert judge.prompts == [] and report["scores"] == []


def test_gate_result_without_checks_is_treated_as_failed(scorer, monkeypatch):
    class Evaluator:
        class RunDirectoryError(Exception):
            pass

        @staticmethod
        def evaluate(run_dir):
            return {"passed": True, "checks": []}

    monkeypatch.setattr(scorer, "_evaluator", lambda: Evaluator)
    judge = FakeJudge(judgment())
    report = scorer.score_run(RUN_006, judge)
    assert report["status"] == "refused_gate_failed" and judge.prompts == []


# --- scoring and threshold boundaries ---------------------------------------------------

@pytest.mark.parametrize("run", [RUN_005, RUN_006])
def test_acceptance_runs_pass_the_gate_and_score(scorer, run):
    judge = FakeJudge(judgment())
    report = scorer.score_run(run, judge)
    assert report["status"] == "scored" and report["passed"] is True
    assert report["gate"] == {"passed": True, "checks_passed": 13, "checks_total": 13, "failed_checks": []}
    assert [s["code"] for s in report["scores"]] == ["Q1", "Q2", "Q3", "Q4", "Q5"]
    assert len(judge.prompts) == 1 and scorer.exit_code(report) == 0


@pytest.mark.parametrize("low, expected", [(4, True), (3, True), (2, False), (1, False), (0, False)])
def test_every_dimension_must_reach_three(scorer, low, expected):
    scores = {d: 4 for d in DIMENSIONS}
    scores["review_effectiveness"] = low
    report = scorer.score_run(RUN_006, FakeJudge(judgment(scores)))
    assert report["status"] == "scored" and report["passed"] is expected
    q4 = next(s for s in report["scores"] if s["code"] == "Q4")
    assert q4["score"] == low and q4["passed"] is expected
    assert scorer.exit_code(report) == (0 if expected else 1)


def test_high_scores_elsewhere_do_not_compensate_for_one_low_dimension(scorer):
    scores = {d: 4 for d in DIMENSIONS}
    scores["test_adequacy"] = 2
    report = scorer.score_run(RUN_006, FakeJudge(judgment(scores)))
    assert report["passed"] is False and "Q2" in report["reason"]


# --- invalid judgments are rejected as a whole --------------------------------------------

@pytest.mark.parametrize("bad_score", [5, -1, 3.0, "3", True, None])
def test_invalid_score_values_are_rejected(scorer, bad_score):
    report = scorer.score_run(RUN_006, FakeJudge(judgment(review_effectiveness={"score": bad_score})))
    assert report["status"] == "invalid_judgment" and report["passed"] is False and report["scores"] == []
    assert scorer.exit_code(report) == 2


@pytest.mark.parametrize("change", ["missing", "duplicate", "extra", "unknown"])
def test_dimension_set_must_match_exactly(scorer, change):
    entries = judgment()["scores"]
    if change == "missing":
        entries.pop()
    elif change == "duplicate":
        entries[-1] = dict(entries[0])
    elif change == "extra":
        entries.append(dict(entries[0], dimension="style"))
    else:
        entries[0]["dimension"] = "style"
    report = scorer.score_run(RUN_006, FakeJudge({"scores": entries}))
    assert report["status"] == "invalid_judgment" and report["passed"] is False


@pytest.mark.parametrize("override", [
    {"justification": ""}, {"justification": "   "}, {"justification": "ok"}, {"justification": None},
    {"evidence": []}, {"evidence": None}, {"evidence": ["the diff"]}, {"evidence": [REF, 7]},
])
def test_each_dimension_needs_an_evidence_based_justification(scorer, override):
    report = scorer.score_run(RUN_006, FakeJudge(judgment(test_adequacy=override)))
    assert report["status"] == "invalid_judgment" and report["passed"] is False


@pytest.mark.parametrize("answer", [
    "All dimensions look good, I would give 4s.",
    "",
    "[1, 2, 3]",
    '{"score": 3}',
    '{"scores": "3,3,3,3,3"}',
    "```json\n{not json}\n```",
])
def test_malformed_responses_are_rejected(scorer, answer):
    report = scorer.score_run(RUN_006, FakeJudge(answer))
    assert report["status"] == "invalid_judgment" and report["passed"] is False


def test_json_in_a_fenced_block_is_accepted(scorer):
    answer = "Here is my judgment:\n```json\n" + json.dumps(judgment()) + "\n```"
    report = scorer.score_run(RUN_006, FakeJudge(answer))
    assert report["status"] == "scored" and report["passed"] is True


def test_a_judge_that_raises_is_an_error_not_a_score(scorer):
    def broken(prompt):
        raise RuntimeError("network down")
    report = scorer.score_run(RUN_006, broken)
    assert report["status"] == "error_judge" and report["passed"] is False


# --- evidence fails closed ------------------------------------------------------------------

def _copy_run(tmp_path, run=RUN_006):
    target = tmp_path / run.name
    shutil.copytree(run, target)
    return target


def _bypass_gate(scorer, monkeypatch):
    """Isolate the evidence checks from the gate (which would also catch most of these)."""
    class Evaluator:
        class RunDirectoryError(Exception):
            pass

        @staticmethod
        def evaluate(run_dir):
            return {"passed": True, "checks": [{"check": "stub", "passed": True}]}

    monkeypatch.setattr(scorer, "_evaluator", lambda: Evaluator)


@pytest.mark.parametrize("damage, reason", [
    (lambda d: (d / "plan.md").unlink(), "missing plan.md"),
    (lambda d: (d / "04-tester-1.jsonl").unlink(), "missing transcript"),
    (lambda d: (d / "events.jsonl").write_text("{not json\n"), "events.jsonl"),
])
def test_missing_or_invalid_evidence_files_fail_closed(scorer, tmp_path, monkeypatch, damage, reason):
    _bypass_gate(scorer, monkeypatch)
    run = _copy_run(tmp_path)
    damage(run)
    judge = FakeJudge(judgment())
    report = scorer.score_run(run, judge)
    assert report["status"] == "error_evidence" and reason in report["reason"]
    assert judge.prompts == [] and report["passed"] is False


@pytest.mark.parametrize("edit, reason", [
    (lambda s: s.pop("outcome_record"), "no verified outcome record"),
    (lambda s: s["outcome_record"].update(verified=False), "no verified outcome record"),
    (lambda s: s["task"].update(acceptance_criteria=[]), "acceptance criteria"),
    (lambda s: s.update(executions=[e for e in s["executions"] if e["role"] != "reviewer"]), "no reviewer execution"),
])
def test_missing_records_in_run_json_fail_closed(scorer, tmp_path, monkeypatch, edit, reason):
    _bypass_gate(scorer, monkeypatch)
    run = _copy_run(tmp_path)
    state = json.loads((run / "run.json").read_text())
    edit(state)
    (run / "run.json").write_text(json.dumps(state))
    judge = FakeJudge(judgment())
    report = scorer.score_run(run, judge)
    assert report["status"] == "error_evidence" and reason in report["reason"] and judge.prompts == []


def test_oversized_evidence_is_refused_not_truncated(scorer, monkeypatch):
    monkeypatch.setattr(scorer, "MAX_EVIDENCE_CHARS", 1000)
    judge = FakeJudge(judgment())
    report = scorer.score_run(RUN_006, judge)
    assert report["status"] == "error_evidence" and "refused instead of truncated" in report["reason"]
    assert judge.prompts == []


def test_unreadable_run_directory_is_an_error(scorer, tmp_path):
    report = scorer.score_run(tmp_path / "missing", FakeJudge(judgment()))
    assert report["status"] == "error_evidence" and scorer.exit_code(report) == 2


def test_evidence_bundle_contents_and_prompt(scorer):
    judge = FakeJudge(judgment())
    report = scorer.score_run(RUN_006, judge)
    keys = set(report["evidence"]["keys"])
    assert {"task.acceptance_criteria", "implementer.edits", "reviewer.reports", "tester.command_output",
            "project_manager.outcome_record", "events"} <= keys
    prompt = judge.prompts[0]
    assert "Tests  45 passed (45)" in prompt  # the exact-command output reaches the judge
    for d in DIMENSIONS:
        assert d in prompt


def test_scoring_never_writes_into_the_run_directory(scorer):
    before = sorted((p.name, p.stat().st_mtime_ns) for p in RUN_006.rglob("*"))
    scorer.score_run(RUN_006, FakeJudge(judgment()))
    assert sorted((p.name, p.stat().st_mtime_ns) for p in RUN_006.rglob("*")) == before


# --- report and CLI ---------------------------------------------------------------------------

def test_report_is_structured_json(scorer, tmp_path):
    response = tmp_path / "scores.json"
    response.write_text(json.dumps(judgment()))
    output = tmp_path / "report.json"
    code = scorer.main([str(RUN_006), "--judge", "response-file", "--judge-response", str(response), "--output", str(output)])
    report = json.loads(output.read_text())
    assert code == 0 and report["passed"] is True
    assert set(report) == {"scorer", "generated_at", "run_dir", "run_id", "rubric", "status", "reason",
                           "review_required", "gate", "source", "evidence", "judge", "judge_response",
                           "scores", "passed"}
    assert report["source"] is None and json.loads(report["judge_response"]) == judgment()
    assert report["rubric"]["sha256"] and report["judge"]["name"] == "response-file"
    assert set(report["scores"][0]) == {"code", "dimension", "score", "pass_threshold", "passed", "justification", "evidence"}


def test_dry_run_calls_no_judge(scorer, capsys):
    assert scorer.main([str(RUN_006), "--dry-run"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "dry_run" and report["judge"] is None and report["passed"] is False


def test_a_judge_must_be_chosen_explicitly(scorer):
    with pytest.raises(SystemExit):
        scorer.main([str(RUN_006)])
    with pytest.raises(SystemExit):
        scorer.main([str(RUN_006), "--judge", "response-file"])


@pytest.mark.parametrize("value", ["0", "-0.5"])
def test_cost_limit_must_be_positive(scorer, value):
    with pytest.raises(SystemExit):
        scorer.main([str(RUN_006), "--judge", "claude", "--max-budget-usd", value])


# --- ClaudeJudge, against a fake binary only -------------------------------------------------------

def _fake_claude(tmp_path, result):
    script = tmp_path / "claude"
    log = tmp_path / "argv.json"
    script.write_text(
        f"#!{sys.executable}\nimport json, sys\n"
        f"sys.stdin.read()\nopen({str(log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        f"print(json.dumps({result!r}))\nsys.exit(0 if {result!r}.get('subtype') == 'success' else 1)\n")
    script.chmod(0o755)
    return str(script), log


def test_claude_judge_passes_the_cost_limit_and_no_tools(scorer, tmp_path):
    binary, log = _fake_claude(tmp_path, {"type": "result", "subtype": "success", "is_error": False,
                                          "result": json.dumps(judgment()), "total_cost_usd": 0.0123,
                                          "session_id": "fake-session-123", "usage": {"input_tokens": 9},
                                          "modelUsage": {"some-model-v1": {"costUSD": 0.0123}}})
    judge = scorer.ClaudeJudge(max_budget_usd=0.2, model="some-model", claude_bin=binary)
    report = scorer.score_run(RUN_006, judge)
    argv = json.loads(log.read_text())
    assert report["status"] == "scored" and report["passed"] is True
    assert argv[argv.index("--max-budget-usd") + 1] == "0.2000"
    assert argv[argv.index("--tools") + 1] == "" and "--no-session-persistence" in argv
    assert argv[argv.index("--model") + 1] == "some-model"
    assert report["judge"]["cost_usd"] == 0.0123 and report["judge"]["max_budget_usd"] == 0.2
    assert report["judge"]["model_used"] == ["some-model-v1"]
    text = json.dumps(report)
    assert "fake-session-123" not in text and "input_tokens" not in text  # no unrelated session metadata


def test_claude_judge_budget_stop_is_an_error(scorer, tmp_path):
    binary, _ = _fake_claude(tmp_path, {"type": "result", "subtype": "error_max_budget_usd", "is_error": True,
                                        "result": None, "total_cost_usd": 0.21})
    report = scorer.score_run(RUN_006, scorer.ClaudeJudge(max_budget_usd=0.2, claude_bin=binary))
    assert report["status"] == "error_judge" and "budget" in report["reason"] and report["passed"] is False


def test_claude_judge_rejects_a_non_positive_budget(scorer):
    with pytest.raises(scorer.ScorerError):
        scorer.ClaudeJudge(max_budget_usd=0)


def test_default_cost_limit_is_set(scorer):
    assert scorer.DEFAULT_MAX_BUDGET_USD == 0.25
    assert scorer.ClaudeJudge().meta["max_budget_usd"] == 0.25


# --- revision-verified source evidence (temporary Git fixtures) ------------------------------

import subprocess


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def _fixture(tmp_path, base, source):
    """A repository with two commits; each side maps path -> content (None: absent)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    shas = []
    for files in (base, source):
        for path, content in files.items():
            target = repo / path
            if content is None:
                if target.exists():
                    target.unlink()
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "--allow-empty", "-m", "step")
        shas.append(_git(repo, "rev-parse", "HEAD"))
    return repo, shas[0], shas[1]


def _edit(path, old, new, replace_all=False, is_error=False):
    return {"tool_name": "Edit", "is_error": is_error,
            "arguments": {"file_path": f"/workspace/{path}", "old_string": old, "new_string": new, "replace_all": replace_all}}


def _write(path, content):
    return {"tool_name": "Write", "is_error": False, "arguments": {"file_path": f"/workspace/{path}", "content": content}}


def _impl(calls, changed):
    return [({"label": "02-implementer-1", "files_changed": changed}, {"tool_calls": calls})]


SRC, TEST = "pkg/src/a.ts", "pkg/tests/a.test.ts"


def test_valid_reconstruction_verifies_and_records_hashes(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "if (x) {\n}\n", TEST: "it('a')\n", "pkg/store.ts": "rule\n"},
                                  {SRC: "if (x > 0) {\n}\n", TEST: "it('a')\nit('b')\n"})
    calls = [_edit(SRC, "if (x)", "if (x > 0)"), _edit(TEST, "it('a')\n", "it('a')\nit('b')\n")]
    evidence, record = scorer.verify_source(repo, base, source, _impl(calls, [SRC, TEST]), [SRC, TEST], ["pkg/store.ts"])
    assert record["base_revision"] == base and record["source_revision"] == source
    assert [f["path"] for f in record["files"]] == sorted([SRC, TEST])
    by_path = {f["path"]: f for f in evidence["source.files"]}
    assert by_path[SRC]["content"] == "if (x > 0) {\n}\n"
    import hashlib
    assert by_path[SRC]["sha256"] == hashlib.sha256(b"if (x > 0) {\n}\n").hexdigest()
    assert "-if (x) {" in evidence["source.diff"] and "+if (x > 0) {" in evidence["source.diff"]
    assert evidence["source.context"][0]["content"] == "rule\n" and record["context"][0]["path"] == "pkg/store.ts"


def test_short_revisions_resolve_to_full_commits(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {SRC: "b\n"})
    _, record = scorer.verify_source(repo, base[:8], source[:8], _impl([_edit(SRC, "a", "b")], [SRC]), [SRC])
    assert record["base_revision"] == base and record["source_revision"] == source


def test_write_creates_a_file_absent_at_base(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {TEST: "new test\n"})
    evidence, _ = scorer.verify_source(repo, base, source, _impl([_write(TEST, "new test\n")], [TEST]), [TEST])
    assert evidence["source.files"][0]["content"] == "new test\n"


def test_replace_all_edit_is_replayed(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "x\nx\n"}, {SRC: "y\ny\n"})
    scorer.verify_source(repo, base, source, _impl([_edit(SRC, "x", "y", replace_all=True)], [SRC]), [SRC])


def test_failed_edit_calls_are_skipped(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {SRC: "b\n"})
    calls = [_edit(SRC, "zzz", "never", is_error=True), _edit(SRC, "a", "b")]
    scorer.verify_source(repo, base, source, _impl(calls, [SRC]), [SRC])


@pytest.mark.parametrize("base, source, calls, changed, message", [
    ({SRC: "x\nx\n"}, {SRC: "y\nx\n"}, [_edit(SRC, "x", "y")], [SRC], "ambiguous"),
    ({SRC: "a\n"}, {SRC: "b\n"}, [_edit(SRC, "missing", "b")], [SRC], "old_string not found"),
    ({SRC: "a\n"}, {SRC: "b\nextra\n"}, [_edit(SRC, "a", "b")], [SRC], "does not match source revision"),
    ({TEST: "t\n"}, {SRC: "b\n"}, [_edit(SRC, "a", "b")], [SRC], "does not exist at the base revision"),
    ({SRC: "a\n"}, {SRC: None}, [_edit(SRC, "a", "b")], [SRC], "does not exist at source revision"),
    ({SRC: "a\n"}, {SRC: "b\n"}, [_edit(SRC, "a", "b")], [SRC, TEST], "differ from measured files_changed"),
    ({SRC: "a\n"}, {SRC: "b\n"}, [], [SRC], "no replayable Implementer edits"),
    ({SRC: "a\n"}, {SRC: "b\n"}, [{"tool_name": "MultiEdit", "is_error": False,
                                   "arguments": {"file_path": f"/workspace/{SRC}", "edits": []}}], [SRC], "cannot be replayed"),
    ({SRC: "a\n"}, {SRC: "b\n"}, [{**_edit(SRC, "a", "b"), "arguments": {"file_path": "/etc/passwd", "old_string": "a",
                                                                          "new_string": "b"}}], [SRC], "outside the repository"),
])
def test_invalid_reconstruction_fails_closed(scorer, tmp_path, base, source, calls, changed, message):
    repo, b, s = _fixture(tmp_path, base, source)
    with pytest.raises(scorer.ScorerError) as error:
        scorer.verify_source(repo, b, s, _impl(calls, changed), changed)
    assert error.value.status == "error_source" and message in error.value.reason


def test_changed_file_outside_the_approved_list_fails(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {SRC: "b\n"})
    with pytest.raises(scorer.ScorerError) as error:
        scorer.verify_source(repo, base, source, _impl([_edit(SRC, "a", "b")], [SRC]), [TEST])
    assert "outside the approved list" in error.value.reason


@pytest.mark.parametrize("which", ["base", "source"])
def test_missing_commit_fails_closed(scorer, tmp_path, which):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {SRC: "b\n"})
    revs = {"base": base, "source": source, which: "0" * 40}
    with pytest.raises(scorer.ScorerError) as error:
        scorer.verify_source(repo, revs["base"], revs["source"], _impl([_edit(SRC, "a", "b")], [SRC]), [SRC])
    assert error.value.status == "error_source"


@pytest.mark.parametrize("rev", ["", "--all", "-x"])
def test_option_like_revisions_are_rejected(scorer, tmp_path, rev):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {SRC: "b\n"})
    with pytest.raises(scorer.ScorerError):
        scorer.verify_source(repo, rev, source, _impl([_edit(SRC, "a", "b")], [SRC]), [SRC])


def test_missing_context_file_fails_closed(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {SRC: "b\n"})
    with pytest.raises(scorer.ScorerError) as error:
        scorer.verify_source(repo, base, source, _impl([_edit(SRC, "a", "b")], [SRC]), [SRC], ["pkg/missing.ts"])
    assert "context file" in error.value.reason


def test_source_is_read_from_git_not_the_working_tree(scorer, tmp_path):
    repo, base, source = _fixture(tmp_path, {SRC: "a\n"}, {SRC: "b\n"})
    (repo / SRC).write_text("working tree edit that must be ignored\n")
    evidence, _ = scorer.verify_source(repo, base, source, _impl([_edit(SRC, "a", "b")], [SRC]), [SRC])
    assert evidence["source.files"][0]["content"] == "b\n"


def test_only_one_revision_is_an_error(scorer):
    report = scorer.score_run(RUN_006, FakeJudge(judgment()), base_revision="ac566ff")
    assert report["status"] == "error_source" and report["passed"] is False


@pytest.mark.parametrize("argv", [["--base-revision", "a"], ["--source-revision", "b"], ["--context-path", "x.ts"]])
def test_cli_requires_both_revisions(scorer, argv):
    with pytest.raises(SystemExit):
        scorer.main([str(RUN_006), "--dry-run", *argv])


# The real MR-CAP-006 commits are present in a full clone; CI's evaluation job uses a
# shallow checkout, so these tests skip there.
BASE_006, SOURCE_006 = "ac566ff", "1d3b3d5"
_have_006 = all(subprocess.run(["git", "-C", str(REPO_ROOT), "cat-file", "-e", f"{rev}^{{commit}}"],
                               capture_output=True).returncode == 0 for rev in (BASE_006, SOURCE_006))
needs_006 = pytest.mark.skipif(not _have_006, reason="MR-CAP-006 commits not in this clone (shallow checkout)")


@needs_006
def test_mr_cap_006_source_evidence_is_verified_and_reaches_the_judge(scorer):
    judge = FakeJudge(judgment())
    report = scorer.score_run(RUN_006, judge, base_revision=BASE_006, source_revision=SOURCE_006,
                              context_paths=["tracker-api/src/store/searches.ts"])
    assert report["status"] == "scored" and report["passed"] is True
    hashes = {f["path"]: f["sha256"] for f in report["source"]["files"]}
    assert hashes == {
        "tracker-api/src/services/facebook-scraper.ts": "8160afea5ac55a6290d796779217c1ebbb03f92188477feab827223b5677354e",
        "tracker-api/tests/services/facebook-scraper.test.ts": "5f2be849e8cb72974d3a1534e171f5a8cf4b60ee3d12d0aa49b400e4c5f0a6ec",
    }
    assert report["source"]["source_revision"].startswith("1d3b3d5")
    prompt = judge.prompts[0]
    assert "export function buildMarketplaceSearchUrl" in prompt      # full source under test
    assert "input.maxPrice <= 0" in prompt                            # store rule for the Reviewer's NaN finding
    assert "source.diff" in prompt and "source.context" in prompt


@needs_006
def test_mr_cap_006_against_the_wrong_source_revision_is_rejected(scorer):
    judge = FakeJudge(judgment())
    report = scorer.score_run(RUN_006, judge, base_revision=BASE_006, source_revision=BASE_006)
    assert report["status"] == "error_source" and "does not match" in report["reason"] and judge.prompts == []


# --- raw response and output protection -----------------------------------------------------------

def test_raw_judge_response_is_kept_when_validation_fails(scorer):
    report = scorer.score_run(RUN_006, FakeJudge("I think it is fine, 4/4 everywhere."))
    assert report["status"] == "invalid_judgment" and report["passed"] is False
    assert report["judge_response"] == "I think it is fine, 4/4 everywhere."


def test_output_never_overwrites_an_existing_file(scorer, tmp_path, capsys):
    existing = tmp_path / "report.json"
    existing.write_text("keep me")
    response = tmp_path / "scores.json"
    response.write_text(json.dumps(judgment()))
    code = scorer.main([str(RUN_006), "--judge", "response-file", "--judge-response", str(response), "--output", str(existing)])
    assert code == 2 and existing.read_text() == "keep me" and "already exists" in capsys.readouterr().err


@pytest.mark.parametrize("where", ["evidence_root", "run_dir"])
def test_output_inside_preserved_evidence_is_refused(scorer, tmp_path, capsys, where):
    run = RUN_006 if where == "evidence_root" else _copy_run(tmp_path)
    target = (scorer.EVIDENCE_ROOT / "rubric-report.json") if where == "evidence_root" else (run / "rubric-report.json")
    code = scorer.main([str(run), "--dry-run", "--output", str(target)])
    assert code == 2 and not target.exists() and "inside preserved evidence" in capsys.readouterr().err


def test_output_to_a_new_path_is_written(scorer, tmp_path):
    target = tmp_path / "out" / "report.json"
    target.parent.mkdir()
    assert scorer.main([str(RUN_006), "--dry-run", "--output", str(target)]) == 0
    assert json.loads(target.read_text())["status"] == "dry_run"
