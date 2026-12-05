"""Capstone Milestone 2: orchestration entry point and permission boundaries.

Deterministic tests for scripts/orchestrate.py, the approval-gate hook, the
project MCP registration and the agent definitions. Claude Code is replaced by
a fake binary (ORCHESTRATOR_CLAUDE_BIN) that emits stream-json transcripts and
records how it was launched, so routing, approval enforcement and per-role
launch settings are checked without model calls. Live execution evidence is
recorded separately (docs/module3/migration-notes.md §8).
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
ORCHESTRATE = REPO_ROOT / "scripts" / "orchestrate.py"
APPROVAL_HOOK = REPO_ROOT / "scripts" / "enforce_approval_gate.py"
AGENTS_DIR = REPO_ROOT / ".claude" / "agents"
ORCHESTRATED_ROLES = ["planner", "implementer", "tester", "project-manager", "reviewer"]
REVIEWER_AGENT = "marketradar-code-reviewer"

PLAN = """### Plan
1. Add the test.

### Files
- `pkg/feature.test.ts` - new regression test

### Risks
None.

### Acceptance Check
Run the tests.
"""

FAKE_CLAUDE = r'''
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
role = args[args.index("--agent") + 1]
scenario_path = Path(os.environ["FAKE_CLAUDE_SCENARIO"])
scenario = json.loads(scenario_path.read_text())
calls_path = scenario_path.with_name("calls.jsonl")
calls = [json.loads(l) for l in calls_path.read_text().splitlines()] if calls_path.exists() else []
index = sum(1 for c in calls if c["role"] == role)
with open(calls_path, "a") as log:
    log.write(json.dumps({"role": role, "agent_role_env": os.environ.get("AGENT_ROLE"),
                         "run_dir_env": os.environ.get("ORCHESTRATION_RUN_DIR"),
                         "argv": args, "prompt": args[args.index("-p") + 1]}) + "\n")
response = scenario[role][min(index, len(scenario[role]) - 1)]
for path, content in response.get("write", {}).items():
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(content)
for path in response.get("delete", []):
    Path(path).unlink()
for path, target in response.get("symlink", {}).items():
    link = Path(path)
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(target)
print(json.dumps({"type": "system", "subtype": "init", "session_id": f"fake-{role}-{index}",
                  "model": "fake", "tools": []}))
containment_log = os.environ.get("CONTAINMENT_AUDIT_LOG")
for number, call in enumerate(response.get("bash", [])):
    # Emulate scripts/contained_test_shell.py: the exact test command, when it is
    # not hook-denied, runs npm through the contained shell, which audits it.
    if containment_log and call["command"] == "npm --prefix tracker-api test" \
            and call.get("contained", True) and not call.get("denied"):
        record = ({"event": "containment_refused", "reason": call["containment_refused"]}
                  if call.get("containment_refused") else
                  {"event": "test_contained", "uid": 65534, "credential_paths_readable": [],
                   "network_probe": call.get("network_probe", "reachable")})
        with open(containment_log, "a") as audit:
            audit.write(json.dumps(record) + "\n")
    tool_id = f"toolu_fake_{role}_{index}_{number}"
    print(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": tool_id, "name": "Bash", "input": {"command": call["command"]}}]}}))
    print(json.dumps({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": tool_id, "is_error": call.get("is_error", False),
         "content": call.get("output", "Tests  1 passed (1)")}]}}))
subtype = response.get("subtype", "success")
print(json.dumps({"type": "result", "subtype": subtype, "is_error": subtype != "success",
                  "result": response["text"], "duration_ms": 1,
                  "total_cost_usd": response.get("cost", 0),
                  "usage": {}, "permission_denials": []}))
sys.exit(0 if subtype == "success" else 1)
'''


@pytest.fixture
def harness(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "pkg").mkdir()
    (repo / "pkg" / "feature.ts").write_text("export const x = 1\n")
    (repo / ".mcp.json").write_text((REPO_ROOT / ".mcp.json").read_text())
    fake = tmp_path / "fake_claude.py"
    fake.write_text(FAKE_CLAUDE)
    launcher = tmp_path / "claude"
    launcher.write_text(f"#!/bin/sh\nexec {sys.executable} {fake} \"$@\"\n")
    launcher.chmod(0o755)
    scenario = tmp_path / "scenario" / "scenario.json"
    scenario.parent.mkdir()
    monkeypatch.setenv("ORCHESTRATOR_REPO_ROOT", str(repo))
    monkeypatch.setenv("ORCHESTRATOR_CLAUDE_BIN", str(launcher))
    monkeypatch.setenv("ORCHESTRATION_RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setenv("STORAGE_STORE", str(tmp_path / "store.db"))
    monkeypatch.setenv("FAKE_CLAUDE_SCENARIO", str(scenario))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec = importlib.util.spec_from_file_location(f"_orchestrate_{uuid.uuid4().hex}", ORCHESTRATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    task = tmp_path / "task.json"
    task.write_text(json.dumps({"task_id": "T-1", "goal": "Add a regression test.",
                                "acceptance_criteria": ["the test exists", "tests pass"]}))

    class Harness:
        orchestrate = module

        def scenario(self, **responses):
            scenario.write_text(json.dumps(responses))

        def calls(self):
            path = scenario.with_name("calls.jsonl")
            return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []

        def plan(self, *extra):
            assert module.main(["plan", "--task", str(task), *extra]) == 0
            return next((tmp_path / "runs").iterdir())

        def state(self, run_dir):
            return json.loads((run_dir / "run.json").read_text())

        def events(self, run_dir):
            return [json.loads(l) for l in (run_dir / "events.jsonl").read_text().splitlines()]

        def repo(self):
            return repo

    return Harness()


TESTER_COMMAND = "npm --prefix tracker-api test"
EXACT_RUN = {"command": TESTER_COMMAND}


def _tester(result, bash=(EXACT_RUN,)):
    return {"text": f"### Result\n{result}\n\n### Validation Performed\nnpm test\n\n### Findings\n{result}",
            "bash": list(bash)}


IMPLEMENT = {"text": "### Changes Made\nAdded test.", "write": {"pkg/feature.test.ts": "test\n"}}


def _approve(harness, run_dir):
    return harness.orchestrate.main(["approve", "--run-dir", str(run_dir), "--approved-by", "human"])


# --- human approval ---------------------------------------------------------------

def test_plan_stops_for_human_approval(harness):
    harness.scenario(planner=[{"text": PLAN}])
    run_dir = harness.plan()
    state = json.loads((run_dir / "run.json").read_text())
    assert state["status"] == "awaiting_approval"
    assert state["plan"]["files"] == ["pkg/feature.test.ts"]
    assert [c["role"] for c in harness.calls()] == ["planner"]


def test_run_refuses_without_approval(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")])
    run_dir = harness.plan()
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 2
    assert [c["role"] for c in harness.calls()] == ["planner"]
    assert not (run_dir.parent.parent / "repo" / "pkg" / "feature.test.ts").exists()


def test_run_refuses_when_plan_changed_after_approval(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")])
    run_dir = harness.plan()
    assert _approve(harness, run_dir) == 0
    (run_dir / "plan.md").write_text(PLAN + "\n- `pkg/feature.ts`\n")
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 2
    assert "implementer" not in [c["role"] for c in harness.calls()]


# --- routing -------------------------------------------------------------------------

def test_tester_fail_routes_back_to_implementer_then_completes(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT, IMPLEMENT],
                     tester=[_tester("FAIL"), _tester("PASS")],
                     **{"project-manager": [{"text": "### Task Outcome\nT-1 COMPLETE"}]})
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 0
    calls = harness.calls()
    assert [c["role"] for c in calls] == [
        "planner", "implementer", "tester", "implementer", "tester", "project-manager"]
    assert "Tester FAIL report (attempt 1)" in calls[3]["prompt"]
    state = json.loads((run_dir / "run.json").read_text())
    assert state["status"] == "complete"
    assert [e.get("result") for e in state["executions"] if e["role"] == "tester"] == ["FAIL", "PASS"]


def test_repeated_failure_escalates_without_project_manager(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("FAIL")])
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir), "--max-attempts", "2"]) == 1
    assert [c["role"] for c in harness.calls()].count("implementer") == 2
    assert "project-manager" not in [c["role"] for c in harness.calls()]
    assert json.loads((run_dir / "run.json").read_text())["status"] == "escalated"


def test_implementer_change_outside_approved_files_escalates(harness):
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/feature.ts": "changed\n"}}],
                     tester=[_tester("PASS")])
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 1
    assert "tester" not in [c["role"] for c in harness.calls()]
    state = json.loads((run_dir / "run.json").read_text())
    assert state["status"] == "escalated" and "pkg/feature.ts" in state["status_reason"]


def test_tester_that_modifies_files_is_escalated(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT],
                     tester=[{**_tester("PASS"), "write": {"pkg/feature.ts": "tester edit\n"}}])
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 1
    assert "project-manager" not in [c["role"] for c in harness.calls()]


def test_unparseable_tester_result_counts_as_fail():
    spec = importlib.util.spec_from_file_location("_orch_parse", ORCHESTRATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.parse_test_result("### Result\nLooks fine to me") == "FAIL"
    assert module.parse_test_result("### Result\n**PASS**\n") == "PASS"


# --- per-role launch settings ---------------------------------------------------

def test_each_role_launches_with_its_own_server_side_identity(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")],
                     **{"project-manager": [{"text": "recorded"}]})
    run_dir = harness.plan()
    _approve(harness, run_dir)
    harness.orchestrate.main(["run", "--run-dir", str(run_dir)])
    for call in harness.calls():
        argv = call["argv"]
        assert call["agent_role_env"] == call["role"]
        assert argv[argv.index("--agent") + 1] == call["role"]
        assert "--strict-mcp-config" in argv
        assert Path(argv[argv.index("--mcp-config") + 1]).name == ".mcp.json"
        assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
        allowed = argv[argv.index("--allowedTools") + 1].split(",")
        assert allowed == harness.orchestrate.ROLE_PROFILES[call["role"]]["allowed"]


def _module():
    spec = importlib.util.spec_from_file_location("_orch_module", ORCHESTRATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _definition(role):
    """Agent definition text for a server-side role (reviewer -> marketradar-code-reviewer)."""
    return (AGENTS_DIR / f"{_module().agent_name(role)}.md").read_text()


def _profiles():
    spec = importlib.util.spec_from_file_location("_orch_profiles", ORCHESTRATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ROLE_PROFILES


@pytest.mark.parametrize("role", ORCHESTRATED_ROLES)
def test_role_mcp_grants_match_server_allow_lists(role):
    storage = json.loads((REPO_ROOT / "mcp-servers/storage/allow-list.json").read_text())
    retrieval = json.loads((REPO_ROOT / "mcp-servers/retrieval/allow-list.json").read_text())
    allowed = set(_profiles()[role]["allowed"])
    granted_storage = {op for op, roles in storage.items() if isinstance(roles, list) and role in roles}
    assert {t.split("__")[2] for t in allowed if t.startswith("mcp__storage__")} == granted_storage
    retrieve_granted = bool(retrieval["retrieve"].get(role, {}).get("granted"))
    assert ("mcp__retrieval__retrieve" in allowed) == retrieve_granted


@pytest.mark.parametrize("role", ORCHESTRATED_ROLES)
def test_role_grants_stay_within_agent_definition(role):
    text = _definition(role)
    tools = {t.strip() for t in re.search(r"^tools:(.*)$", text, re.M).group(1).split(",")}
    for grant in _profiles()[role]["allowed"]:
        assert grant.split("(")[0] in tools, f"{role} grant {grant} is not in its definition"


def test_tester_bash_is_limited_to_the_run_tests_command():
    bash = [g for g in _profiles()["tester"]["allowed"] if g.startswith("Bash")]
    assert bash == ["Bash(npm --prefix tracker-api test)"]


# --- registration and agent definitions --------------------------------------------

def test_mcp_registration_points_at_module4_servers_with_env_role():
    config = json.loads((REPO_ROOT / ".mcp.json").read_text())["mcpServers"]
    assert set(config) == {"storage", "retrieval"}
    for name, server in config.items():
        assert server["args"] == [f"mcp-servers/{name}/server.py"]
        assert (REPO_ROOT / server["args"][0]).is_file()
        # Role comes only from the launching process; unset means "" and is denied.
        assert server["env"] == {"AGENT_ROLE": "${AGENT_ROLE:-}"}


@pytest.mark.parametrize("role", ORCHESTRATED_ROLES)
def test_agent_definitions_use_module4_tool_signatures(role):
    text = _definition(role)
    for module3_argument in ("calling_role", "project_id", "classification_ceiling", "entry_type", "entry_id"):
        assert module3_argument not in text
    if "mcp__retrieval__retrieve" in text:
        assert "query:" in text and "top_k:" in text
    if "mcp__storage__write_entry" in text:
        assert "key:" in text and "value:" in text


# --- approval-gate hook -------------------------------------------------------------

def _hook(payload, tmp_path):
    env = {**os.environ, "APPROVAL_AUDIT_LOG": str(tmp_path / "approval-audit.jsonl")}
    completed = subprocess.run([sys.executable, str(APPROVAL_HOOK)], input=json.dumps(payload),
                               capture_output=True, text=True, env=env, check=True)
    return json.loads(completed.stdout) if completed.stdout.strip() else None


@pytest.mark.parametrize("payload", [
    {"tool_name": "Bash", "tool_input": {"command": "python3 scripts/orchestrate.py approve --run-dir x --approved-by me"}},
    {"tool_name": "Bash", "tool_input": {"command": "echo '{}' > /runs/x/approval.json"}},
    {"tool_name": "Write", "tool_input": {"file_path": "/runs/x/approval.json", "content": "{}"}},
    {"tool_name": "Edit", "tool_input": {"file_path": "/runs/x/approval.json"}},
    {"tool_name": "Bash", "tool_input": {}},
])
def test_approval_gate_denies_agent_approval(payload, tmp_path):
    output = _hook(payload, tmp_path)
    assert output["hookSpecificOutput"]["permissionDecision"] == "deny"
    record = json.loads((tmp_path / "approval-audit.jsonl").read_text().splitlines()[-1])
    assert record["event"] == "approval_gate_denied"


@pytest.mark.parametrize("payload", [
    {"tool_name": "Bash", "tool_input": {"command": "python3 scripts/orchestrate.py run --run-dir x"}},
    {"tool_name": "Bash", "tool_input": {"command": "npm --prefix tracker-api test"}},
    {"tool_name": "Write", "tool_input": {"file_path": "tracker-api/tests/a.test.ts"}},
])
def test_approval_gate_allows_other_calls(payload, tmp_path):
    assert _hook(payload, tmp_path) is None


def test_approval_gate_hook_is_registered():
    settings = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text())
    entries = settings["hooks"]["PreToolUse"]
    gate = [e for e in entries if any("enforce_approval_gate.py" in h["command"] for h in e["hooks"])]
    assert gate and set(gate[0]["matcher"].split("|")) >= {"Bash", "Write", "Edit"}


# --- Code Reviewer stage (opt-in: plan --review) --------------------------------------

def _review(verdict, *severities):
    findings = "\n".join(f"- Severity: {s}\n  File: pkg/feature.test.ts\n  Issue: x" for s in severities)
    return {"text": f"### Findings\n{findings or 'None.'}\n\nOverall: ok.\n\n### Verdict\n{verdict}\n"}


PM_DONE = {"project-manager": [{"text": "### Task Outcome\nT-1 COMPLETE"}]}


def _labels(state):
    return [e["label"] for e in state["executions"]]


def test_review_is_off_by_default_and_the_four_role_run_is_unchanged(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT, IMPLEMENT],
                     tester=[_tester("FAIL"), _tester("PASS")], **PM_DONE)
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 0
    calls = harness.calls()
    assert [c["role"] for c in calls] == [
        "planner", "implementer", "tester", "implementer", "tester", "project-manager"]
    state = harness.state(run_dir)
    assert state["review_required"] is False and state["approval"]["review_required"] is False
    assert state["expected_roles"] == ["planner", "implementer", "tester", "project-manager"]
    assert _labels(state) == ["01-planner", "02-implementer-1", "03-tester-1",
                              "04-implementer-2", "05-tester-2", "06-project-manager"]
    assert "Code review outcome: NOT_RUN" in calls[-1]["prompt"]
    events = harness.events(run_dir)
    assert not [e for e in events if e["event"] == "review_result"]
    routed = [e for e in events if e["event"] == "routed_to_implementer"]
    assert len(routed) == 1 and "source" not in routed[0]


def test_run_approved_before_the_review_stage_existed_still_runs(harness):
    """run.json and the approval record without a review flag (e.g. MR-CAP-001) mean a four-role run."""
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")], **PM_DONE)
    run_dir = harness.plan()
    _approve(harness, run_dir)
    state = harness.state(run_dir)
    state.pop("review_required")
    state["approval"].pop("review_required")
    (run_dir / "run.json").write_text(json.dumps(state))
    (run_dir / "approval.json").write_text(json.dumps(state["approval"]))
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 0
    assert [c["role"] for c in harness.calls()] == ["planner", "implementer", "tester", "project-manager"]


def test_review_approve_runs_reviewer_between_implementer_and_tester(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")],
                     **{REVIEWER_AGENT: [_review("APPROVE", "Low")]}, **PM_DONE)
    run_dir = harness.plan("--review")
    assert harness.state(run_dir)["expected_roles"] == [
        "planner", "implementer", "reviewer", "tester", "project-manager"]
    _approve(harness, run_dir)
    assert harness.state(run_dir)["approval"]["review_required"] is True
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 0
    calls = harness.calls()
    assert [c["role"] for c in calls] == ["planner", "implementer", REVIEWER_AGENT, "tester", "project-manager"]
    review_call = calls[2]
    assert review_call["agent_role_env"] == "reviewer"
    argv = review_call["argv"]
    assert argv[argv.index("--allowedTools") + 1].split(",") == harness.orchestrate.ROLE_PROFILES["reviewer"]["allowed"]
    assert "--strict-mcp-config" in argv and argv[argv.index("--permission-mode") + 1] == "dontAsk"
    assert "### Verdict" in review_call["prompt"] and "pkg/feature.test.ts" in review_call["prompt"]
    assert "Code review outcome: APPROVE" in calls[-1]["prompt"]
    assert "Severity: Low" in calls[-1]["prompt"]
    state = harness.state(run_dir)
    assert state["status"] == "complete"
    assert _labels(state) == ["01-planner", "02-implementer-1", "03-reviewer-1", "04-tester-1", "05-project-manager"]
    reviewer = state["executions"][2]
    assert reviewer["role"] == "reviewer" and reviewer["agent"] == REVIEWER_AGENT
    assert (reviewer["verdict"], reviewer["explicit_verdict"], reviewer["high_findings"]) == ("APPROVE", "APPROVE", 0)
    assert "tool_calls" in reviewer and (run_dir / "03-reviewer-1.prompt.md").exists()
    review_events = [e for e in harness.events(run_dir) if e["event"] == "review_result"]
    assert [(e["verdict"], e["reasons"]) for e in review_events] == [("APPROVE", [])]


@pytest.mark.parametrize("first_review", [
    _review("APPROVE", "High"),          # a High-severity finding rejects despite APPROVE
    _review("REJECT", "Low"),            # an explicit REJECT verdict
], ids=["high-severity", "explicit-reject"])
def test_review_reject_routes_back_to_implementer_before_testing(harness, first_review):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT, IMPLEMENT], tester=[_tester("PASS")],
                     **{REVIEWER_AGENT: [first_review, _review("APPROVE")]}, **PM_DONE)
    run_dir = harness.plan("--review")
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 0
    calls = harness.calls()
    assert [c["role"] for c in calls] == [
        "planner", "implementer", REVIEWER_AGENT, "implementer", REVIEWER_AGENT, "tester", "project-manager"]
    assert "Code Reviewer REJECT report (attempt 1)" in calls[3]["prompt"]
    routed = [e for e in harness.events(run_dir) if e["event"] == "routed_to_implementer"]
    assert [(e["attempt"], e.get("source")) for e in routed] == [(1, "reviewer")]
    review_events = [e for e in harness.events(run_dir) if e["event"] == "review_result"]
    assert [e["verdict"] for e in review_events] == ["REJECT", "APPROVE"]
    state = harness.state(run_dir)
    assert [e.get("verdict") for e in state["executions"] if e["role"] == "reviewer"] == ["REJECT", "APPROVE"]
    assert "Code review outcome: APPROVE (Code Reviewer attempt 2" in calls[-1]["prompt"]


def test_repeated_review_rejection_escalates_at_the_attempt_limit(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")],
                     **{REVIEWER_AGENT: [_review("REJECT")]}, **PM_DONE)
    run_dir = harness.plan("--review")
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir), "--max-attempts", "2"]) == 1
    roles = [c["role"] for c in harness.calls()]
    assert roles.count("implementer") == 2 and roles.count(REVIEWER_AGENT) == 2
    assert "tester" not in roles and "project-manager" not in roles
    state = harness.state(run_dir)
    assert state["status"] == "escalated"
    assert state["status_reason"] == "code review still rejecting after 2 implementer attempts"


def test_review_rejection_and_test_failure_share_one_attempt_limit(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("FAIL")],
                     **{REVIEWER_AGENT: [_review("APPROVE"), _review("REJECT")]}, **PM_DONE)
    run_dir = harness.plan("--review")
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir), "--max-attempts", "2"]) == 1
    assert [c["role"] for c in harness.calls()] == [
        "planner", "implementer", REVIEWER_AGENT, "tester", "implementer", REVIEWER_AGENT]
    assert harness.state(run_dir)["status"] == "escalated"


def test_reviewer_that_modifies_files_is_escalated(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")],
                     **{REVIEWER_AGENT: [{**_review("APPROVE"), "write": {"pkg/feature.ts": "reviewer edit\n"}}]})
    run_dir = harness.plan("--review")
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 1
    assert "tester" not in [c["role"] for c in harness.calls()]
    assert "reviewer modified files" in harness.state(run_dir)["status_reason"]


def test_run_refuses_when_review_requirement_changed_after_approval(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")])
    run_dir = harness.plan("--review")
    assert _approve(harness, run_dir) == 0
    state = harness.state(run_dir)
    state["review_required"] = False
    (run_dir / "run.json").write_text(json.dumps(state))
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 2
    assert "implementer" not in [c["role"] for c in harness.calls()]


def test_run_refuses_review_run_without_approval(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")])
    run_dir = harness.plan("--review")
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 2
    assert [c["role"] for c in harness.calls()] == ["planner"]


@pytest.mark.parametrize("report, verdict, explicit, high", [
    ("- Severity: Medium\n\n### Verdict\nAPPROVE", "APPROVE", "APPROVE", 0),
    ("### Verdict\nAPPROVE with conditions", "APPROVE", "APPROVE", 0),
    ("- **Severity:** High\n\n### Verdict\nAPPROVE", "REJECT", "APPROVE", 1),
    ("| Severity | High |\n\n### Verdict\nAPPROVE", "REJECT", "APPROVE", 1),
    ("### Verdict\n**REJECT**", "REJECT", "REJECT", 0),
    ("Looks fine overall.", "REJECT", None, 0),          # no readable verdict: fail closed
    ("### Verdict\nLGTM", "REJECT", None, 0),
])
def test_parse_review_verdict(report, verdict, explicit, high):
    decision = _module().parse_review_verdict(report)
    assert (decision["verdict"], decision["explicit_verdict"], decision["high_findings"]) == (verdict, explicit, high)
    assert bool(decision["reasons"]) == (verdict == "REJECT")


def _load_run_reviewer():
    spec = importlib.util.spec_from_file_location("_run_reviewer", REPO_ROOT / "scripts" / "run-reviewer.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_reviewer_profile_matches_the_ci_advisory_reviewer_grants():
    reviewer = _load_run_reviewer()
    profile = _profiles()["reviewer"]
    assert profile["allowed"] == reviewer.ALLOWED_TOOLS.split(",")
    assert profile["disallowed"] == reviewer.DISALLOWED_TOOLS.split(",")
    assert _module().agent_name("reviewer") == reviewer.REVIEWER_AGENT == REVIEWER_AGENT
    assert reviewer.MCP_AGENT_ROLE == "reviewer"


# --- D18: exact Tester command (hook scope and orchestrator safeguard) ---------------

BASH_HOOK = REPO_ROOT / "scripts" / "enforce_bash_scope.py"


def _load(path):
    spec = importlib.util.spec_from_file_location(f"_load_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PIPED = {"command": f"{TESTER_COMMAND} 2>&1 | tail -40"}


def _run_and_state(harness, *tester_responses, review=False):
    reviewer = {REVIEWER_AGENT: [_review("APPROVE")]} if review else {}
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT, IMPLEMENT],
                     tester=list(tester_responses), **reviewer, **PM_DONE)
    run_dir = harness.plan(*(["--review"] if review else []))
    _approve(harness, run_dir)
    code = harness.orchestrate.main(["run", "--run-dir", str(run_dir)])
    return code, run_dir, harness.state(run_dir)


def test_tester_command_constant_matches_the_hook_and_the_grant():
    hook = _load(BASH_HOOK)
    assert _module().TESTER_COMMAND == hook.ORCHESTRATED_TESTER_COMMAND == TESTER_COMMAND
    assert f"Bash({TESTER_COMMAND})" in _profiles()["tester"]["allowed"]


@pytest.mark.parametrize("review", [False, True], ids=["four-role", "five-role"])
def test_exact_command_pass_completes_and_records_the_check(harness, review):
    code, run_dir, state = _run_and_state(harness, _tester("PASS"), review=review)
    assert code == 0 and state["status"] == "complete"
    roles = [e["role"] for e in state["executions"]]
    assert roles == ["planner", "implementer"] + (["reviewer"] if review else []) + ["tester", "project-manager"]
    tester = next(e for e in state["executions"] if e["role"] == "tester")
    assert tester["command_check"] == {"unauthorized": [], "authorized_successes": 1, "parse_error": None}
    checks = [e for e in harness.events(run_dir) if e["event"] == "tester_command_check"]
    assert [(c["attempt"], c["unauthorized"], c["authorized_successes"]) for c in checks] == [(1, [], 1)]


def test_every_child_session_carries_the_orchestration_marker(harness):
    code, run_dir, _ = _run_and_state(harness, _tester("PASS"), review=True)
    assert code == 0
    calls = harness.calls()
    assert {c["run_dir_env"] for c in calls} == {str(run_dir)}
    assert {c["agent_role_env"] for c in calls} == {
        "planner", "implementer", "reviewer", "tester", "project-manager"}


@pytest.mark.parametrize("bash", [
    (), ({**EXACT_RUN, "is_error": True},),
], ids=["no-command", "command-errored"])
@pytest.mark.parametrize("review", [False, True], ids=["four-role", "five-role"])
def test_pass_without_successful_exact_command_is_not_accepted(harness, bash, review):
    code, run_dir, state = _run_and_state(harness, _tester("PASS", bash=bash), review=review)
    assert code == 1 and state["status"] == "escalated"
    assert "reported PASS without a successful" in state["status_reason"]
    assert "project-manager" not in [e["role"] for e in state["executions"]]
    assert "outcome_record" not in state


@pytest.mark.parametrize("bash", [
    (EXACT_RUN, PIPED),
    (PIPED,),
    ({**PIPED, "is_error": True}, EXACT_RUN),
    ({"command": "git diff"}, EXACT_RUN),
], ids=["exact-then-piped", "piped-only-mr-cap-002", "denied-attempt-then-exact", "other-command"])
@pytest.mark.parametrize("result", ["PASS", "FAIL"])
def test_any_other_tester_command_escalates(harness, bash, result):
    code, run_dir, state = _run_and_state(harness, _tester(result, bash=bash), _tester("PASS"))
    assert code == 1 and state["status"] == "escalated"
    assert "Bash commands other than" in state["status_reason"]
    assert [e["role"] for e in state["executions"]] == ["planner", "implementer", "tester"]
    tester = state["executions"][-1]
    assert tester["result"] == result
    assert tester["command_check"]["unauthorized"] == [c["command"] for c in bash if c != EXACT_RUN]


def test_fail_with_exact_command_is_still_routed_back(harness):
    code, run_dir, state = _run_and_state(harness, _tester("FAIL"), _tester("PASS"))
    assert code == 0 and state["status"] == "complete"
    assert [e.get("result") for e in state["executions"] if e["role"] == "tester"] == ["FAIL", "PASS"]


def _hook_decision(env, command, **tool_input):
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
               "tool_input": {"command": command, **tool_input}}
    run = subprocess.run([sys.executable, "-I", str(BASH_HOOK)], input=json.dumps(payload),
                         capture_output=True, text=True, env=env, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)["hookSpecificOutput"]["permissionDecision"] if run.stdout.strip() else None


def test_hook_enforces_exact_command_in_the_orchestrated_tester_environment(tmp_path):
    orchestrate = _module()
    run_dir = tmp_path / "run"
    env = orchestrate.child_environment("tester", run_dir)
    assert _hook_decision(env, TESTER_COMMAND) is None
    assert _hook_decision(env, PIPED["command"]) == "deny"
    assert _hook_decision(env, TESTER_COMMAND, run_in_background=True) == "deny"
    records = [json.loads(l) for l in (run_dir / "hook-audit" / "bash-audit-log.jsonl").read_text().splitlines()]
    assert [(r["event"], r["role"], r["command"]) for r in records] == [
        ("bash_command_authorized", "tester", TESTER_COMMAND),
        ("bash_command_denied", "tester", PIPED["command"]),
        ("bash_command_denied", "tester", TESTER_COMMAND)]


@pytest.mark.parametrize("role", ["planner", "implementer", "reviewer", "project-manager"])
def test_hook_exact_scope_applies_only_to_the_tester_child(tmp_path, role):
    env = _module().child_environment(role, tmp_path / "run")
    assert _hook_decision(env, "git diff") is None


# --- D18: Tester command rules in the orchestrated Tester prompt ---------------------

def _section_text(prompt, heading):
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", prompt, re.S | re.M)
    return match.group(1).strip() if match else None


@pytest.mark.parametrize("review", [False, True], ids=["four-role", "five-role"])
def test_tester_prompt_carries_the_command_rules_only_for_the_tester(harness, review):
    code, run_dir, _ = _run_and_state(harness, _tester("PASS"), review=review)
    assert code == 0
    rules = harness.orchestrate.TESTER_COMMAND_RULES
    calls = harness.calls()
    tester_prompts = [c["prompt"] for c in calls if c["role"] == "tester"]
    assert len(tester_prompts) == 1
    assert _section_text(tester_prompts[0], "Relevant Context") == rules
    assert tester_prompts[0].count(rules) == 1
    for call in calls:
        if call["role"] != "tester":
            assert "Command rules for this session" not in call["prompt"], call["role"]
            assert rules not in call["prompt"], call["role"]
    saved = (run_dir / next(e["label"] for e in harness.state(run_dir)["executions"]
                            if e["role"] == "tester")).with_suffix(".prompt.md").read_text()
    assert saved == tester_prompts[0]


def test_tester_rules_are_present_on_every_tester_attempt(harness):
    code, _, _ = _run_and_state(harness, _tester("FAIL"), _tester("PASS"))
    assert code == 0
    prompts = [c["prompt"] for c in harness.calls() if c["role"] == "tester"]
    assert len(prompts) == 2
    assert all(_section_text(p, "Relevant Context") == _module().TESTER_COMMAND_RULES for p in prompts)
    assert "Tester FAIL report (attempt 1)" not in prompts[1]


def test_tester_command_rules_state_each_required_rule():
    rules = _module().TESTER_COMMAND_RULES
    assert f"exactly `{TESTER_COMMAND}`, character for character" in rules
    for operator in ("`|`", "| tail", "`>`", "`2>&1`", "`&&`", "`;`", "`||`", "`&`", "`cd`",
                     "extra arguments or flags"):
        assert operator in rules, operator
    assert "Read the results from that response" in rules
    assert "Never retry a denied command, in its original or any modified form" in rules
    assert "report FAIL, quote the error and stop" in rules
    assert [line[:2] for line in rules.splitlines()[1:]] == [f"{n}." for n in range(1, 9)]
    assert rules.count(f"`{TESTER_COMMAND}`") == 2  # rule 1 and rule 7, both the exact command


def _rule(number):
    lines = _module().TESTER_COMMAND_RULES.splitlines()[1:]
    return next(line for line in lines if line.startswith(f"{number}. "))


def test_gap1_bash_is_only_for_the_authorized_command():
    """MR-CAP-004 gap (a): the Tester used Bash for `git status` to check scope itself."""
    assert _rule(1).startswith("1. Use the Bash tool only to run the tests")
    rule = _rule(3)
    assert "Do not use Bash for anything else, including repository inspection" in rule
    for command in ("`git`", "`ls`", "`cat`", "`find`", "`head`", "`grep`"):
        assert command in rule, command
    assert "use only the read-only Read, Grep and Glob tools" in rule


def test_gap1_scope_verification_belongs_to_the_orchestrator():
    rule = _rule(4)
    assert "Do not verify file changes or repository scope yourself" in rule
    assert "The Orchestrator performs file-scope verification" in rule
    assert "enforces the approved file list" in rule


def test_gap1_tester_prompt_carries_the_measured_changed_files(harness):
    code, _, _ = _run_and_state(harness, _tester("PASS"), review=True)
    assert code == 0
    prompt = next(c["prompt"] for c in harness.calls() if c["role"] == "tester")
    assert _section_text(prompt, "Approved Files") == (
        "Changed files (measured by the Orchestrator): `pkg/feature.test.ts`")
    assert "Rely on the changed-file list it gives you" in _section_text(prompt, "Relevant Context")


def test_gap2_denial_is_never_retried_or_treated_as_permission():
    rule = _rule(6)
    assert "Any other command is denied before it runs and escalates this run to a human" in rule
    assert "Never retry a denied command, in its original or any modified form" in rule
    assert "never treat a denial as permission to run a different command" in rule


def test_gap2_authorized_command_still_runs_once_after_a_denial():
    """MR-CAP-004 gap (b): rule 4 was read as forbidding the authorized command after a denial."""
    rule = _rule(7)
    assert "A denial does not withdraw the authorized test command" in rule
    assert f"run `{TESTER_COMMAND}` exactly once" in rule
    assert "The run is still escalated" in rule
    assert "do not try another command" not in _module().TESTER_COMMAND_RULES


def test_gap2_denials_are_reported_accurately():
    rule = _rule(8)
    assert "Report every denial accurately: name the denied command and quote the error verbatim" in rule
    assert "do not work around it" in rule


MR_CAP_004_GIT = {"command": "git -C /workspace status --porcelain", "is_error": True,
                  "output": "PreToolUse:Bash hook error: bash_command_denied: ..."}


@pytest.mark.parametrize("bash, result, successes", [
    ((MR_CAP_004_GIT,), "FAIL", 0),             # MR-CAP-004 as it happened
    ((MR_CAP_004_GIT, EXACT_RUN), "PASS", 1),   # the behaviour rule 7 now asks for
], ids=["mr-cap-004-stopped", "denied-then-exact-run"])
@pytest.mark.parametrize("review", [False, True], ids=["four-role", "five-role"])
def test_denied_inspection_command_still_escalates(harness, bash, result, successes, review):
    """The rules change does not weaken the safeguard: any denied command escalates."""
    code, run_dir, state = _run_and_state(harness, _tester(result, bash=bash), _tester("PASS"),
                                          review=review)
    assert code == 1 and state["status"] == "escalated"
    assert "git -C /workspace status --porcelain" in state["status_reason"]
    tester = state["executions"][-1]
    assert tester["role"] == "tester" and tester["result"] == result
    assert tester["command_check"] == {"unauthorized": ["git -C /workspace status --porcelain"],
                                       "authorized_successes": successes, "parse_error": None}
    assert "project-manager" not in [e["role"] for e in state["executions"]]
    assert [c["role"] for c in harness.calls()].count("tester") == 1


@pytest.mark.parametrize("command", [
    "git -C /workspace status --porcelain", "git status", "git diff --stat", "ls tracker-api/src",
    "cat tracker-api/package.json", "find tracker-api -name '*.ts'", "head -5 tracker-api/package.json",
    "grep -r ScraperError tracker-api/src",
])
def test_hook_denies_repository_inspection_for_the_orchestrated_tester(tmp_path, command):
    env = _module().child_environment("tester", tmp_path / "run")
    assert _hook_decision(env, command) == "deny"


@pytest.mark.parametrize("operator", ["2>&1 | tail -40", "| tail", "> out.txt", "2>&1", "&& true",
                                      "; true", "|| true", "&", "-- --reporter=verbose"])
def test_every_operator_the_rules_forbid_is_denied_by_the_hook(tmp_path, operator):
    env = _module().child_environment("tester", tmp_path / "run")
    assert _hook_decision(env, f"{TESTER_COMMAND} {operator}") == "deny"
    assert _hook_decision(env, f"cd tracker-api && npm test") == "deny"


# --- parse_plan_files: only item-leading paths are approved (MR-CAP-005 defect) -------

MR_CAP_005_FILES = (
    "- `tracker-api/tests/services/search-runner.test.ts` (new): regression tests for "
    "`RunSearchError`. Its path mirrors `src/services/search-runner.ts` (decision-002).\n\n"
    "No other files should be created or modified."
)


def _plan_with_files(files_body):
    return f"### Plan\n1. Do it.\n\n### Files\n{files_body}\n\n### Risks\nNone.\n\n### Acceptance Check\nRun tests.\n"


def test_parse_plan_files_ignores_explanatory_paths_mr_cap_005():
    parse = _module().parse_plan_files
    assert parse(_plan_with_files(MR_CAP_005_FILES)) == ["tracker-api/tests/services/search-runner.test.ts"]


@pytest.mark.parametrize("run", ["MR-CAP-001-20261123T200956Z", "MR-CAP-002-20261123T214642Z",
                                 "MR-CAP-003-20261124T025448Z", "MR-CAP-004-20261124T032724Z"])
def test_parse_plan_files_reproduces_every_preserved_live_plan(run):
    """The fix must not change the approved list of any real plan (read-only replay)."""
    evidence = REPO_ROOT / "eval" / "capstone" / "evidence" / run
    recorded = json.loads((evidence / "run.json").read_text())["plan"]["files"]
    assert _module().parse_plan_files((evidence / "plan.md").read_text()) == recorded


@pytest.mark.parametrize("body, expected", [
    ("- `pkg/a.ts` - new regression test", ["pkg/a.ts"]),
    ("- `pkg/a.ts`: **new**. Tests for `b`.\n- `pkg/b.ts` (new): see `pkg/c.ts`.", ["pkg/a.ts", "pkg/b.ts"]),
    ("* `pkg/a.ts`\n+ `pkg/b.ts`", ["pkg/a.ts", "pkg/b.ts"]),
    ("1. `pkg/a.ts` - first\n2) `pkg/b.ts` - second", ["pkg/a.ts", "pkg/b.ts"]),
    ("- **`pkg/a.ts`** - bold path", ["pkg/a.ts"]),
    ("- pkg/a.ts - bare path", ["pkg/a.ts"]),
    ("- New files:\n  - `pkg/a.ts`\n  - `pkg/b.ts`", ["pkg/a.ts", "pkg/b.ts"]),
    ("- `./pkg/a.ts`\n- `pkg/a.ts` again", ["pkg/a.ts"]),
], ids=["dash", "two-items-with-explanations", "star-plus", "numbered", "bold", "bare", "nested", "dedupe"])
def test_parse_plan_files_accepts_listed_formats(body, expected):
    assert _module().parse_plan_files(_plan_with_files(body)) == expected


@pytest.mark.parametrize("body", [
    "No other files should be created or modified; `pkg/a.ts` stays as it is.",
    "`pkg/a.ts` is the only file.",
    "- Only test files change; see `pkg/a.ts`.",
    "- `a.ts` - no directory",
    "",
], ids=["prose", "unlisted-line", "item-not-led-by-path", "no-directory", "empty"])
def test_parse_plan_files_rejects_unlisted_or_unsafe_paths(body):
    assert _module().parse_plan_files(_plan_with_files(body)) == []


def test_parse_plan_files_only_reads_the_files_section():
    plan = _plan_with_files("- `pkg/a.ts` - new").replace("1. Do it.", "1. Edit `pkg/other.ts`.")
    plan = plan.replace("None.", "- `pkg/risk.ts` might break")
    assert _module().parse_plan_files(plan) == ["pkg/a.ts"]


def test_plan_step_records_only_the_listed_file_for_the_mr_cap_005_plan(harness):
    harness.scenario(planner=[{"text": _plan_with_files(
        "- `pkg/feature.test.ts` (new): tests. Its path mirrors `src/feature.ts` (decision-002).\n\n"
        "No other files should be created or modified.")}])
    run_dir = harness.plan("--review")
    assert harness.state(run_dir)["plan"]["files"] == ["pkg/feature.test.ts"]
    _approve(harness, run_dir)
    assert harness.state(run_dir)["approval"]["approved_files"] == ["pkg/feature.test.ts"]


def test_plan_without_a_listed_file_still_escalates(harness):
    harness.scenario(planner=[{"text": _plan_with_files("Only `pkg/feature.test.ts` changes.")}])
    assert harness.orchestrate.main(["plan", "--task", str(harness.repo().parent / "task.json")]) == 1
    run_dir = next((harness.repo().parent / "runs").iterdir())
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and state["status_reason"] == "planner returned no file list"


def test_explanatory_path_is_not_an_approved_file_for_the_implementer(harness):
    """End to end: writing the explanatory path escalates as out of scope."""
    harness.scenario(
        planner=[{"text": _plan_with_files(
            "- `pkg/feature.test.ts` (new): tests. Its path mirrors `src/feature.ts`.")}],
        implementer=[{"text": "### Changes Made\nx", "write": {"pkg/feature.test.ts": "t\n", "src/feature.ts": "x\n"}}],
        tester=[_tester("PASS")])
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 1
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "src/feature.ts" in state["status_reason"]


# --- Capstone execution controls: cost budgets (E-5) -----------------------------------

def _budget_arg(call):
    argv = call["argv"]
    return float(argv[argv.index("--max-budget-usd") + 1])


def test_every_session_gets_a_step_budget_and_limits_are_recorded(harness):
    code, run_dir, state = _run_and_state(harness, _tester("PASS"), review=True)
    assert code == 0 and state["status"] == "complete"
    module = harness.orchestrate
    assert state["limits"] == {"step_budget_usd": module.DEFAULT_STEP_BUDGET_USD,
                               "run_budget_usd": module.DEFAULT_RUN_BUDGET_USD,
                               "step_timeout_seconds": module.STEP_TIMEOUT_SECONDS,
                               "max_attempts": 2}
    assert {_budget_arg(c) for c in harness.calls()} == {module.DEFAULT_STEP_BUDGET_USD}
    assert all(e["budget_usd"] == module.DEFAULT_STEP_BUDGET_USD for e in state["executions"])
    approval = json.loads((run_dir / "approval.json").read_text())
    assert approval["limits"] == {k: v for k, v in state["limits"].items() if k != "max_attempts"}


def test_max_attempts_is_recorded_in_run_json(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT],
                     tester=[_tester("FAIL")], **PM_DONE)
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir), "--max-attempts", "3"]) == 1
    state = harness.state(run_dir)
    assert state["limits"]["max_attempts"] == 3
    assert state["status_reason"] == "tests still failing after 3 implementer attempts"


def test_plan_flags_set_the_budgets(harness):
    harness.scenario(planner=[{"text": PLAN}])
    run_dir = harness.plan("--step-budget-usd", "0.25", "--run-budget-usd", "1.5")
    state = harness.state(run_dir)
    assert state["limits"]["step_budget_usd"] == 0.25 and state["limits"]["run_budget_usd"] == 1.5
    assert _budget_arg(harness.calls()[0]) == 0.25


@pytest.mark.parametrize("value", ["0", "-1"])
def test_non_positive_budget_is_rejected(harness, value):
    with pytest.raises(SystemExit):
        harness.orchestrate.main(["plan", "--task", str(harness.repo().parent / "task.json"),
                                  "--step-budget-usd", value])


def test_step_budget_is_capped_by_the_run_budget_left(harness):
    harness.scenario(planner=[{"text": PLAN, "cost": 0.30}], implementer=[{**IMPLEMENT, "cost": 0.50}],
                     tester=[_tester("PASS")], **PM_DONE)
    run_dir = harness.plan("--step-budget-usd", "0.60", "--run-budget-usd", "1.00")
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 0
    budgets = {c["role"]: _budget_arg(c) for c in harness.calls()}
    assert budgets["planner"] == 0.60 and budgets["implementer"] == 0.60
    assert budgets["tester"] == pytest.approx(0.20)  # 1.00 - 0.30 - 0.50


@pytest.mark.parametrize("role", ["implementer", "tester"])
def test_session_stopped_by_its_budget_escalates(harness, role):
    stopped = {"text": "", "subtype": "error_max_budget_usd", "cost": 0.61}
    responses = {"planner": [{"text": PLAN}], "implementer": [IMPLEMENT], "tester": [_tester("PASS")], **PM_DONE}
    responses[role] = [stopped]
    harness.scenario(**responses)
    run_dir = harness.plan()
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 1
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "stopped by the cost budget" in state["status_reason"]
    assert state["executions"][-1]["role"] == role and state["executions"][-1]["budget_exceeded"] is True
    assert "project-manager" not in [e["role"] for e in state["executions"]]


def test_planner_stopped_by_its_budget_escalates(harness):
    harness.scenario(planner=[{"text": "", "subtype": "error_max_budget_usd", "cost": 0.7}])
    assert harness.orchestrate.main(["plan", "--task", str(harness.repo().parent / "task.json")]) == 1
    state = harness.state(next((harness.repo().parent / "runs").iterdir()))
    assert state["status"] == "escalated" and "planner session stopped by the cost budget" in state["status_reason"]


def test_exhausted_run_budget_stops_before_the_next_role_starts(harness):
    harness.scenario(planner=[{"text": PLAN, "cost": 0.40}], implementer=[{**IMPLEMENT, "cost": 0.60}],
                     tester=[_tester("PASS")], **PM_DONE)
    run_dir = harness.plan("--run-budget-usd", "1.00")
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 1
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "tester attempt 1 stopped by the cost budget" in state["status_reason"]
    assert [c["role"] for c in harness.calls()] == ["planner", "implementer"]
    assert [e["role"] for e in state["executions"]] == ["planner", "implementer"]
    exhausted = [e for e in harness.events(run_dir) if e["event"] == "budget_exhausted"]
    assert [(e["role"], e["run_budget_usd"]) for e in exhausted] == [("tester", 1.0)]


def test_project_manager_blocked_by_the_run_budget_escalates(harness):
    harness.scenario(planner=[{"text": PLAN, "cost": 0.5}], implementer=[{**IMPLEMENT, "cost": 0.5}],
                     tester=[{**_tester("PASS"), "cost": 0.5}], **PM_DONE)
    run_dir = harness.plan("--run-budget-usd", "1.50")
    _approve(harness, run_dir)
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 1
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "project-manager session stopped" in state["status_reason"]
    assert "outcome_record" not in state


def test_run_refuses_when_cost_limits_changed_after_approval(harness):
    harness.scenario(planner=[{"text": PLAN}])
    run_dir = harness.plan()
    _approve(harness, run_dir)
    state = harness.state(run_dir)
    state["limits"]["run_budget_usd"] = 50.0
    (run_dir / "run.json").write_text(json.dumps(state))
    assert harness.orchestrate.main(["run", "--run-dir", str(run_dir)]) == 2
    refused = [e for e in harness.events(run_dir) if e["event"] == "implementation_refused"]
    assert refused[-1]["reason"] == "cost limits changed after approval"


# --- Capstone execution controls: protected paths -----------------------------------

def test_every_session_denies_file_tools_on_credentials_proc_and_evidence(harness):
    code, run_dir, _ = _run_and_state(harness, _tester("PASS"), review=True)
    assert code == 0
    home = str(Path.home().resolve() if Path.home().exists() else Path.home())
    runs = str((harness.repo().parent / "runs").resolve())
    for call in harness.calls():
        argv = call["argv"]
        denied = argv[argv.index("--disallowedTools") + 1].split(",")
        for path in (f"{home}/.claude", "/proc", runs):
            for tool in ("Read", "Edit", "Write"):
                assert f"{tool}(/{path})" in denied and f"{tool}(/{path}/**)" in denied, (call["role"], tool, path)
        role = "reviewer" if call["role"] == REVIEWER_AGENT else call["role"]
        assert argv[argv.index("--allowedTools") + 1].split(",") == harness.orchestrate.ROLE_PROFILES[role]["allowed"]


# --- Capstone execution controls: test containment (E-4) ----------------------------

CONTAINED_SHELL = REPO_ROOT / "scripts" / "contained_test_shell.py"


def test_only_the_tester_runs_npm_scripts_through_the_contained_shell(tmp_path):
    orchestrate = _module()
    tester = orchestrate.child_environment("tester", tmp_path)
    assert tester["npm_config_script_shell"] == str(CONTAINED_SHELL)
    assert tester["CONTAINMENT_AUDIT_LOG"] == str(tmp_path / "hook-audit" / "test-containment-log.jsonl")
    for role in ("planner", "implementer", "reviewer", "project-manager"):
        env = orchestrate.child_environment(role, tmp_path)
        assert "CONTAINMENT_AUDIT_LOG" not in env
        assert env.get("npm_config_script_shell") != str(CONTAINED_SHELL)


def test_contained_pass_completes_and_records_the_containment_check(harness):
    code, run_dir, state = _run_and_state(harness, _tester("PASS"))
    assert code == 0 and state["status"] == "complete"
    tester = next(e for e in state["executions"] if e["role"] == "tester")
    assert tester["containment"]["contained_runs"] == 1 and tester["containment"]["refused"] == []
    assert tester["containment"]["uids"] == [65534]


@pytest.mark.parametrize("result", ["PASS", "FAIL"])
def test_test_command_without_a_containment_record_escalates(harness, result):
    code, _, state = _run_and_state(harness, _tester(result, bash=({**EXACT_RUN, "contained": False},)),
                                    _tester("PASS"))
    assert code == 1 and state["status"] == "escalated"
    assert "without a test containment record" in state["status_reason"]
    assert [e["role"] for e in state["executions"]] == ["planner", "implementer", "tester"]


def test_refused_containment_escalates_instead_of_routing_back(harness):
    refused = {**EXACT_RUN, "is_error": True, "output": "contained_test_shell: refused",
               "containment_refused": "credential material is readable by the contained user"}
    code, _, state = _run_and_state(harness, _tester("FAIL", bash=(refused,)), _tester("PASS"))
    assert code == 1 and state["status"] == "escalated"
    assert "test containment refused" in state["status_reason"]
    assert [e["role"] for e in state["executions"]] == ["planner", "implementer", "tester"]


@pytest.mark.parametrize("probe, expected", [("reachable", "escalated"), ("blocked", "complete")])
def test_dedicated_container_requires_network_blocked_tests(harness, probe, expected):
    harness.orchestrate.EXECUTION_BOUNDARY = "dedicated-container"
    code, _, state = _run_and_state(harness, _tester("PASS", bash=({**EXACT_RUN, "network_probe": probe},)))
    assert state["status"] == expected
    if expected == "escalated":
        assert "not network-blocked" in state["status_reason"]


# The contained shell itself: real privilege drop, so these need root.
needs_root = pytest.mark.skipif(os.geteuid() != 0, reason="the contained shell drops privileges from root")


def _contained(script, tmp_path, **env):
    log = tmp_path / "containment.jsonl"
    base = {"PATH": os.environ["PATH"], "CONTAINMENT_AUDIT_LOG": str(log),
            "CAPSTONE_ORCHESTRATOR_HOME": str(tmp_path / "home"),
            "CAPSTONE_TEST_PROBE_ADDRESS": "127.0.0.1:9"}
    run = subprocess.run([sys.executable, "-I", str(CONTAINED_SHELL), "-c", script],
                         capture_output=True, text=True, env={**base, **env}, timeout=60)
    records = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    return run, records


@needs_root
def test_contained_shell_drops_root_and_scrubs_the_environment(tmp_path):
    run, records = _contained('id -u; id -G; env | cut -d= -f1 | sort | tr "\\n" " "', tmp_path,
                              ANTHROPIC_API_KEY="sk-test-not-real", CLAUDE_CODE_OAUTH_TOKEN="not-real")
    assert run.returncode == 0, run.stderr
    uid, groups, names = run.stdout.splitlines()
    assert uid == "65534" and groups == "65534"
    assert "ANTHROPIC_API_KEY" not in names and "CLAUDE_CODE_OAUTH_TOKEN" not in names
    assert "CONTAINMENT_AUDIT_LOG" not in names
    assert records[-1]["event"] == "test_contained" and records[-1]["no_new_privs"] is True


@needs_root
def test_contained_shell_cannot_read_a_root_only_credential(tmp_path):
    secret = tmp_path / "home" / ".claude" / ".credentials.json"
    secret.parent.mkdir(parents=True)
    secret.write_text("not-a-real-token")
    secret.chmod(0o600)
    run, records = _contained(f'cat "{secret}" 2>/dev/null && echo LEAKED || echo denied', tmp_path)
    assert run.stdout.strip() == "denied"
    assert records[-1]["event"] == "test_contained" and records[-1]["credential_paths_readable"] == []
    assert str(secret) in records[-1]["credential_paths_checked"]
    assert "not-a-real-token" not in json.dumps(records)


@needs_root
def test_contained_shell_refuses_when_a_credential_is_readable(tmp_path):
    import tempfile
    open_dir = Path(tempfile.mkdtemp(dir="/tmp"))
    try:
        open_dir.chmod(0o755)
        secret = open_dir / ".claude" / ".credentials.json"
        secret.parent.mkdir()
        secret.parent.chmod(0o755)
        secret.write_text("not-a-real-token")
        secret.chmod(0o644)
        run, records = _contained("echo SHOULD-NOT-RUN", tmp_path, CAPSTONE_ORCHESTRATOR_HOME=str(open_dir))
        assert run.returncode == 126 and "SHOULD-NOT-RUN" not in run.stdout
        assert records[-1]["event"] == "containment_refused"
        assert str(secret) in records[-1]["credential_paths_readable"]
        assert "not-a-real-token" not in json.dumps(records)
    finally:
        subprocess.run(["rm", "-rf", str(open_dir)], check=True)


@needs_root
def test_contained_shell_refuses_when_policy_is_blocked_but_network_is_reachable(tmp_path):
    import socket
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        address = f"127.0.0.1:{listener.getsockname()[1]}"
        run, records = _contained("echo SHOULD-NOT-RUN", tmp_path, CAPSTONE_TEST_NETWORK_POLICY="blocked",
                                  CAPSTONE_TEST_PROBE_ADDRESS=address)
    assert run.returncode == 126 and "SHOULD-NOT-RUN" not in run.stdout
    assert records[-1]["event"] == "containment_refused" and records[-1]["network_probe"] == "reachable"


@needs_root
def test_contained_shell_records_unenforced_network_policy_honestly(tmp_path):
    import socket
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        run, records = _contained("true", tmp_path,
                                  CAPSTONE_TEST_PROBE_ADDRESS=f"127.0.0.1:{listener.getsockname()[1]}")
    assert run.returncode == 0
    assert records[-1]["network_policy"] == "not_enforced" and records[-1]["network_probe"] == "reachable"


def test_contained_shell_refuses_without_root(tmp_path):
    shell = [sys.executable, "-I", str(CONTAINED_SHELL), "-c", "echo SHOULD-NOT-RUN"]
    if os.geteuid() == 0:
        shell = ["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", *shell]
    run = subprocess.run(shell, capture_output=True, text=True, env={"PATH": os.environ["PATH"]}, timeout=60)
    assert run.returncode == 126 and "SHOULD-NOT-RUN" not in run.stdout
    assert "not running as root" in run.stderr


def test_entrypoint_allows_only_loopback_and_never_the_docker_dns_resolver():
    """Static check of the run-container firewall; the live check is run-orchestration.sh verify."""
    script = (REPO_ROOT / "scripts" / "orchestration-entrypoint.sh").read_text()
    rules = [line.strip() for line in script.splitlines() if re.search(r"ip6?tables -w -I OUTPUT \d", line)]
    v4 = [r for r in rules if r.lstrip("&").strip().startswith("iptables")]
    v6 = [r for r in rules if "ip6tables" in r]
    assert [re.search(r"OUTPUT (\d)", r).group(1) for r in v4] == ["1", "2", "3"]
    assert '-d "$DOCKER_DNS" -j REJECT' in v4[0] and 'DOCKER_DNS="127.0.0.11"' in script
    assert "-o lo -d 127.0.0.0/8 -j ACCEPT" in v4[1]
    assert v4[2].endswith('"${owner[@]}" -j REJECT \\')
    assert "OUTPUT 1" in v6[0] and "-o lo -d ::1/128 -j ACCEPT" in v6[0]
    assert "OUTPUT 2" in v6[1] and '"${owner[@]}" -j REJECT' in v6[1]
    assert all('"${owner[@]}"' in r for r in rules)  # every rule is scoped to the contained uid
    # The entrypoint refuses to start unless loopback works and external and DNS are blocked.
    for condition in ('[ "$loopback" = "open" ]', '[ "$external" = "blocked" ]', '[ "$dns" = "blocked" ]'):
        assert condition in script
    assert script.rstrip().splitlines()[-1].startswith("exec setpriv --bounding-set=-net_admin,-net_raw")


def test_boundary_verification_checks_loopback_external_dns_credentials_and_npm():
    source = (REPO_ROOT / "scripts" / "verify_execution_boundary.py").read_text()
    for name in ("tests_loopback_permitted", "tests_external_network_blocked", "tests_dns_blocked",
                 "tests_network_blocked", "tests_cannot_read_credentials", "tests_credential_read_attempts_denied",
                 "tests_get_no_credential_variables", "authorized_test_command_works_contained",
                 "git_snapshot_after_contained_tests", "retrieval_vector_mode", "git_dir_read_only"):
        start = source.index(f'check("{name}"')
        following = source.find("check(", start + 1)
        call = source[start:following if following != -1 else len(source)]
        assert "required=False" not in call, f"{name} must be a required check"


def test_every_session_denies_file_tools_on_the_repository_git_directory(harness):
    code, _, _ = _run_and_state(harness, _tester("PASS"), review=True)
    assert code == 0
    git_dir = str((harness.repo() / ".git").resolve())
    for call in harness.calls():
        argv = call["argv"]
        denied = argv[argv.index("--disallowedTools") + 1].split(",")
        for tool in ("Read", "Edit", "Write"):
            assert f"{tool}(/{git_dir})" in denied and f"{tool}(/{git_dir}/**)" in denied, (call["role"], tool)


def test_launcher_mounts_git_read_only_after_the_read_write_workspace():
    script = (REPO_ROOT / "scripts" / "run-orchestration.sh").read_text()
    workspace = script.index('-v "${REPO_ROOT}:/workspace:rw"')
    git_ro = script.index('-v "${REPO_ROOT}/.git:/workspace/.git:ro"')
    assert git_ro > workspace  # the later, more specific mount wins
    assert 'if [ ! -d "${REPO_ROOT}/.git" ]' in script  # refuses a gitfile it cannot mount read-only


def test_boundary_vector_probe_uses_the_real_retrieval_server_and_requires_vector_mode():
    """The E-6 retrieval check must not pass on keyword fallback or a lowered threshold."""
    spec = importlib.util.spec_from_file_location("_verify_boundary", REPO_ROOT / "scripts" / "verify_execution_boundary.py")
    verify = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verify)
    assert "mcp-servers/retrieval/server.py" in verify.RETRIEVAL_PROBE and "PythonStdioTransport" in verify.RETRIEVAL_PROBE
    assert "RETRIEVAL_SIMILARITY_THRESHOLD" not in (REPO_ROOT / "scripts" / "verify_execution_boundary.py").read_text()
    source = (REPO_ROOT / "scripts" / "verify_execution_boundary.py").read_text()
    call = source[source.index('check("retrieval_vector_mode"'):]
    assert 'top.get("retrieval_method") == "vector"' in call and '"via vector" in success[-1]["detail"]' in call
    assert "module.snapshot(" in verify.SNAPSHOT_PROBE


def test_run_with_execution_controls_stays_readable_by_the_capstone_evaluator(harness):
    """run.json gains limits, budgets and containment; the evaluator must still read it."""
    code, run_dir, state = _run_and_state(harness, _tester("PASS"), review=True)
    assert code == 0 and "limits" in state
    run = subprocess.run([sys.executable, str(REPO_ROOT / "eval" / "capstone" / "evaluate_orchestrated_run.py"),
                          str(run_dir)], capture_output=True, text=True, timeout=120)
    report = json.loads(run.stdout)
    by_name = {c["check"]: c["passed"] for c in report["checks"]}
    assert len(by_name) == 13
    # Checks that read the fields this change touches; the fake binary cannot
    # produce MCP audit logs, so MCP-dependent checks are not asserted here.
    for name in ("routing_order", "approval_before_implementation", "file_scope", "tool_authorization",
                 "no_permission_denials", "tester_command_evidence", "tester_result_consistent",
                 "retry_routing_consistent", "review_gate"):
        assert by_name[name], (name, report)


@pytest.mark.parametrize("args", [[], ["-x", "true"], ["-c"]], ids=["no-args", "wrong-flag", "no-script"])
def test_contained_shell_rejects_anything_but_the_npm_shell_form(args):
    run = subprocess.run([sys.executable, "-I", str(CONTAINED_SHELL), *args], capture_output=True,
                         text=True, env={"PATH": os.environ["PATH"]}, timeout=60)
    assert run.returncode == 126


# --- rollback on terminal escalation or failure ---------------------------------------

def _rollback_events(harness, run_dir):
    return [e for e in harness.events(run_dir) if e["event"] == "rollback"]


def _run(harness, *plan_args):
    run_dir = harness.plan(*plan_args)
    assert _approve(harness, run_dir) == 0
    return run_dir, harness.orchestrate.main(["run", "--run-dir", str(run_dir)])


def _actions(summary):
    return {p["path"]: p["action"] for p in summary["paths"]}


def test_rollback_restores_modified_file_bytes_and_mode_on_scope_escalation(harness):
    original = harness.repo() / "pkg" / "feature.ts"
    original.chmod(0o750)
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/feature.ts": "changed\n"}}],
                     tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    assert original.read_text() == "export const x = 1\n"
    assert stat_mode(original) == 0o750
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "outside the approved list" in state["status_reason"]
    summary = state["rollback"]
    assert summary["outcome"] == "complete" and summary["verified"] is True
    assert summary["status"] == "escalated" and summary["reason"] == state["status_reason"]
    assert _actions(summary) == {"pkg/feature.ts": "restored"}
    events = _rollback_events(harness, run_dir)
    assert len(events) == 1 and events[0]["paths"] == summary["paths"]
    # The rollback event precedes the terminal status event.
    names = [e["event"] for e in harness.events(run_dir)]
    assert names.index("rollback") < names.index("run_escalated")
    # The post-run version is kept, privately, outside the repository and the run directory.
    store = Path(summary["store"])
    assert (store / "after" / "pkg" / "feature.ts").read_text() == "changed\n"
    assert not str(store).startswith(str(harness.repo())) and not str(store).startswith(str(run_dir))
    assert stat_mode(store) == 0o700
    # run.json carries no baseline index or post-session hashes.
    raw = (run_dir / "run.json").read_text()
    assert '"_rollback"' not in raw and '"files_after"' not in raw and '"index"' not in raw
    assert state["rollback_baseline"]["entries"] >= 2


def stat_mode(path):
    return path.stat().st_mode & 0o7777


def test_rollback_removes_new_files_and_new_directories_after_the_attempt_limit(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("FAIL")])
    run_dir, code = _run(harness)
    assert code == 1
    assert not (harness.repo() / "pkg" / "feature.test.ts").exists()
    assert (harness.repo() / "pkg").is_dir()  # held baseline files; kept
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "tests still failing" in state["status_reason"]
    assert _actions(state["rollback"]) == {"pkg/feature.test.ts": "deleted"}
    assert state["rollback"]["outcome"] == "complete"


def test_rollback_prunes_only_directories_the_run_created(harness):
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/new/deep/x.ts": "x\n"}}],
                     tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    assert not (harness.repo() / "pkg" / "new").exists()
    assert (harness.repo() / "pkg" / "feature.ts").exists()
    assert _actions(harness.state(run_dir)["rollback"]) == {"pkg/new/deep/x.ts": "deleted"}


def test_rollback_recreates_a_file_the_run_deleted(harness):
    existing = harness.repo() / "pkg" / "feature.test.ts"
    existing.write_text("old test\n")
    existing.chmod(0o640)
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "removed", "delete": ["pkg/feature.test.ts"]}],
                     tester=[_tester("FAIL")])
    run_dir, code = _run(harness)
    assert code == 1
    assert existing.read_text() == "old test\n" and stat_mode(existing) == 0o640
    summary = harness.state(run_dir)["rollback"]
    assert _actions(summary) == {"pkg/feature.test.ts": "recreated"}
    entry = summary["paths"][0]
    assert entry["baseline"] == "file" and entry["post_session_sha256"] is None
    assert entry["post_run_copy"] is None


def test_rollback_leaves_unrelated_user_changes_alone(harness):
    repo = harness.repo()
    (repo / "notes.txt").write_text("my local notes\n")
    (repo / "pkg" / "other.ts").write_text("user edit\n")
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/feature.ts": "changed\n"}}],
                     tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    assert (repo / "notes.txt").read_text() == "my local notes\n"
    assert (repo / "pkg" / "other.ts").read_text() == "user edit\n"
    assert set(_actions(harness.state(run_dir)["rollback"])) == {"pkg/feature.ts"}


def test_rollback_on_failed_session_and_on_budget_stop(harness):
    for subtype, status in (("error_during_execution", "failed"), ("error_max_budget_usd", "escalated")):
        harness.scenario(planner=[{"text": PLAN}],
                         implementer=[{**IMPLEMENT, "subtype": subtype}], tester=[_tester("PASS")])
        run_dir, code = _run(harness)
        assert code == 1
        state = harness.state(run_dir)
        assert state["status"] == status
        assert _actions(state["rollback"]) == {"pkg/feature.test.ts": "deleted"}
        assert not (harness.repo() / "pkg" / "feature.test.ts").exists()
        shutil.rmtree(run_dir.parent)  # runs root, incl. .rollback: harness.plan() takes its only entry


def test_retry_keeps_the_implementers_changes_and_success_is_not_rolled_back(harness):
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[IMPLEMENT, {"text": "### Changes Made\nkept the test"}],
                     tester=[_tester("FAIL"), _tester("PASS")], **PM_DONE)
    run_dir, code = _run(harness)
    assert code == 0
    state = harness.state(run_dir)
    assert state["status"] == "complete"
    # Attempt 2 started from attempt 1's working tree, and the result stays.
    assert (harness.repo() / "pkg" / "feature.test.ts").read_text() == "test\n"
    assert "rollback" not in state and not _rollback_events(harness, run_dir)
    assert [e["event"] for e in harness.events(run_dir)].count("routed_to_implementer") == 1


def test_review_reject_retry_is_not_rolled_back(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT],
                     tester=[_tester("PASS")],
                     **{REVIEWER_AGENT: [_review("REJECT", "High"), _review("APPROVE")]}, **PM_DONE)
    run_dir, code = _run(harness, "--review")
    assert code == 0
    assert (harness.repo() / "pkg" / "feature.test.ts").exists()
    assert not _rollback_events(harness, run_dir)


def test_escalation_without_file_changes_records_no_rollback(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[{"text": "no changes"}],
                     tester=[_tester("FAIL")])
    run_dir, code = _run(harness)
    assert code == 1 and harness.state(run_dir)["status"] == "escalated"
    assert "rollback" not in harness.state(run_dir) and not _rollback_events(harness, run_dir)


def test_rollback_never_writes_through_a_symlink(harness, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("outside content\n")
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "linked", "symlink": {"pkg/feature.ts": str(outside)}}],
                     tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    target = harness.repo() / "pkg" / "feature.ts"
    assert not target.is_symlink() and target.read_text() == "export const x = 1\n"
    assert outside.read_text() == "outside content\n"
    entry = harness.state(run_dir)["rollback"]["paths"][0]
    assert entry["action"] == "restored" and entry["post_run_copy"] == f"symlink -> {outside}"


def test_unsafe_paths_are_rejected(harness, tmp_path):
    repo = harness.repo()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (repo / "pkg" / "linkdir").symlink_to(elsewhere, target_is_directory=True)
    unsafe = harness.orchestrate.unsafe_path
    assert unsafe(repo, "pkg/linkdir/x.ts").startswith("symlinked directory")
    assert unsafe(repo, "../x.ts") == "unsafe path"
    assert unsafe(repo, "/etc/passwd") == "unsafe path"
    assert unsafe(repo, ".git/config") == "path inside .git"
    assert unsafe(repo, "pkg/feature.ts/x") .startswith("not a directory")
    assert unsafe(repo, "pkg/new/dir/x.ts") is None


def _rollback_state(harness, tmp_path, expected):
    module = harness.orchestrate
    store = tmp_path / "store"
    index = module.capture_baseline(harness.repo(), store)
    return {"_rollback": {"store": store, "index": index, "offset": 0},
            "executions": [{"role": "implementer", "files_after": expected}]}


def test_rollback_skips_paths_edited_after_the_session(harness, tmp_path):
    module = harness.orchestrate
    repo = harness.repo()
    (repo / "pkg" / "second.ts").write_text("second\n")
    state = _rollback_state(harness, tmp_path, {})
    # The session left these contents ...
    (repo / "pkg" / "feature.ts").write_text("session\n")
    (repo / "pkg" / "second.ts").write_text("session two\n")
    state["executions"][0]["files_after"] = {
        "pkg/feature.ts": module._snapshot_hash(repo / "pkg" / "feature.ts"),
        "pkg/second.ts": module._snapshot_hash(repo / "pkg" / "second.ts")}
    # ... then someone edited one of them again before the rollback.
    (repo / "pkg" / "feature.ts").write_text("human edit\n")
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    summary = module.rollback_run(run_dir, state, "escalated", "test")
    assert _actions(summary) == {"pkg/feature.ts": "conflict", "pkg/second.ts": "restored"}
    assert (repo / "pkg" / "feature.ts").read_text() == "human edit\n"
    assert (repo / "pkg" / "second.ts").read_text() == "second\n"
    assert summary["outcome"] == "partial"


def test_rollback_failure_keeps_the_terminal_status(harness, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("disk full")
    monkeypatch.setattr(harness.orchestrate, "rollback_run", broken)
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/feature.ts": "changed\n"}}],
                     tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "outside the approved list" in state["status_reason"]
    assert state["rollback"]["outcome"] == "failed" and "disk full" in state["rollback"]["error"]
    assert _rollback_events(harness, run_dir)[0]["outcome"] == "failed"
    assert harness.events(run_dir)[-1]["event"] == "run_escalated"


def test_baseline_store_inside_the_repository_fails_closed(harness, monkeypatch):
    with pytest.raises(RuntimeError, match="inside the repository"):
        harness.orchestrate.capture_baseline(harness.repo(), harness.repo() / ".store")
    monkeypatch.setattr(harness.orchestrate, "rollback_store", lambda run_id: harness.repo() / ".store")
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "rollback baseline" in state["status_reason"]
    assert "implementer" not in [c["role"] for c in harness.calls()]
    assert not (harness.repo() / ".store").exists()


def test_rollback_restores_permissions_in_place_and_on_recreate(harness, tmp_path):
    """Regression: the mode must be set with fchmod while the descriptor is open.

    In-place: the session changes both bytes and mode, so only fchmod can restore
    the mode. Recreate: 0o664 is narrowed to 0o644 by a 022 umask unless fchmod
    sets it. Either a missing fchmod or one on a closed descriptor fails this test.
    """
    module = harness.orchestrate
    repo = harness.repo()
    in_place = repo / "pkg" / "feature.ts"
    in_place.chmod(0o750)
    recreated = repo / "pkg" / "shared.ts"
    recreated.write_text("shared\n")
    recreated.chmod(0o664)
    state = _rollback_state(harness, tmp_path, {})
    in_place.write_text("session\n")
    in_place.chmod(0o600)
    recreated.unlink()
    state["executions"][0]["files_after"] = {
        "pkg/feature.ts": module._snapshot_hash(in_place), "pkg/shared.ts": None}
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    old_umask = os.umask(0o022)
    try:
        summary = module.rollback_run(run_dir, state, "escalated", "test")
    finally:
        os.umask(old_umask)
    assert _actions(summary) == {"pkg/feature.ts": "restored", "pkg/shared.ts": "recreated"}
    assert summary["outcome"] == "complete" and summary["verified"] is True
    assert in_place.read_text() == "export const x = 1\n" and stat_mode(in_place) == 0o750
    assert recreated.read_text() == "shared\n" and stat_mode(recreated) == 0o664


# --- rollback-store retention -----------------------------------------------------------

def _store_of(harness, run_dir):
    return Path(harness.state(run_dir)["rollback_baseline"]["store"])


def test_store_is_removed_after_a_completed_run(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")], **PM_DONE)
    run_dir, code = _run(harness)
    assert code == 0
    baseline = harness.state(run_dir)["rollback_baseline"]
    assert harness.state(run_dir)["status"] == "complete"
    assert baseline["removed"] is True and baseline["removal_reason"] == "run complete"
    assert baseline["removal_error"] is None and not _store_of(harness, run_dir).exists()
    assert (harness.repo() / "pkg" / "feature.test.ts").exists()  # the run's work is untouched


def test_store_is_retained_after_a_rollback(harness):
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/feature.ts": "changed\n"}}],
                     tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    baseline = harness.state(run_dir)["rollback_baseline"]
    assert baseline.get("retained") is True and "removed" not in baseline
    store = _store_of(harness, run_dir)
    assert (store / "after" / "pkg" / "feature.ts").read_text() == "changed\n"
    assert (store / "index.json").exists()


def test_store_is_retained_when_the_rollback_itself_fails(harness, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("disk full")
    monkeypatch.setattr(harness.orchestrate, "rollback_run", broken)
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/feature.ts": "changed\n"}}],
                     tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1
    state = harness.state(run_dir)
    assert state["rollback"]["outcome"] == "failed"
    assert state["rollback_baseline"].get("retained") is True
    assert (_store_of(harness, run_dir) / "index.json").exists()


def test_store_is_removed_after_an_escalation_without_file_changes(harness):
    harness.scenario(planner=[{"text": PLAN}], implementer=[{"text": "no changes"}],
                     tester=[_tester("FAIL")])
    run_dir, code = _run(harness)
    assert code == 1
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "rollback" not in state
    assert state["rollback_baseline"]["removed"] is True
    assert state["rollback_baseline"]["removal_reason"] == "no files changed; no rollback"
    assert not _store_of(harness, run_dir).exists()


def test_partial_baseline_capture_is_removed_and_the_run_escalates(harness, monkeypatch):
    module = harness.orchestrate
    real_write = module._write_private
    calls = {"n": 0}

    def failing_write(path, data):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("no space left on device")
        return real_write(path, data)

    monkeypatch.setattr(module, "_write_private", failing_write)
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")])
    run_dir, code = _run(harness)
    assert code == 1 and calls["n"] == 2
    state = harness.state(run_dir)
    assert state["status"] == "escalated" and "rollback baseline could not be captured" in state["status_reason"]
    baseline = state["rollback_baseline"]
    assert baseline["capture_failed"] is True and baseline["removed"] is True
    assert not Path(baseline["store"]).exists()
    assert "implementer" not in [c["role"] for c in harness.calls()]


def test_cleanup_failure_keeps_the_terminal_status(harness, monkeypatch):
    def broken_rmtree(path, *args, **kwargs):
        raise PermissionError("read-only file system")
    monkeypatch.setattr(harness.orchestrate.shutil, "rmtree", broken_rmtree)
    harness.scenario(planner=[{"text": PLAN}], implementer=[IMPLEMENT], tester=[_tester("PASS")], **PM_DONE)
    run_dir, code = _run(harness)
    assert code == 0
    state = harness.state(run_dir)
    assert state["status"] == "complete" and state["status_reason"] == "tester PASS"
    assert state["rollback_baseline"]["removed"] is False
    assert "read-only file system" in state["rollback_baseline"]["removal_error"]


def test_store_removal_refuses_unsafe_paths(harness, tmp_path):
    module = harness.orchestrate
    runs = Path(os.environ["ORCHESTRATION_RUNS_DIR"])
    state = {"run_id": "T-1-x"}
    expected = runs / ".rollback" / "T-1-x"

    def refused(store, run_state=state):
        record = module.remove_rollback_store(run_state, store, "test")
        return record["removed"] is False and record["removal_error"].startswith("refused")

    # A path other than this run's store, including the repository itself.
    assert refused(harness.repo())
    assert refused(runs / ".rollback" / "other-run")
    assert harness.repo().exists() and (harness.repo() / "pkg" / "feature.ts").exists()
    # Invalid run ids.
    assert refused(runs / ".rollback" / "..", {"run_id": ".."})
    assert refused(runs / "x", {"run_id": "../x"})
    # The store itself is a symlink: refused, and its target survives.
    target = tmp_path / "target"
    (target / "keep").mkdir(parents=True)
    expected.parent.mkdir(parents=True, exist_ok=True)
    expected.symlink_to(target, target_is_directory=True)
    assert refused(expected)
    assert (target / "keep").is_dir()
    expected.unlink()
    # The .rollback container is a symlink: refused.
    shutil.rmtree(runs / ".rollback")
    (runs / ".rollback").symlink_to(target, target_is_directory=True)
    (target / "T-1-x").mkdir()
    assert refused(expected)
    assert (target / "T-1-x").is_dir()
    (runs / ".rollback").unlink()
    # A regular file where the store should be: refused.
    expected.parent.mkdir(parents=True)
    expected.write_text("not a store\n")
    assert refused(expected) and expected.read_text() == "not a store\n"
    expected.unlink()
    # The exact store directory is removed.
    (expected / "blobs").mkdir(parents=True)
    record = module.remove_rollback_store(state, expected, "test")
    assert record["removed"] is True and record["removal_error"] is None and not expected.exists()


def test_store_inside_the_repository_is_never_removed(harness, monkeypatch):
    monkeypatch.setenv("ORCHESTRATION_RUNS_DIR", str(harness.repo() / "runs"))
    store = harness.repo() / "runs" / ".rollback" / "T-1-x"
    store.mkdir(parents=True)
    record = harness.orchestrate.remove_rollback_store({"run_id": "T-1-x"}, store, "test")
    assert record["removed"] is False and "inside the repository" in record["removal_error"]
    assert store.is_dir()


def test_retention_records_contain_no_store_contents(harness):
    harness.scenario(planner=[{"text": PLAN}],
                     implementer=[{"text": "done", "write": {"pkg/feature.ts": "SECRET-LIKE-CONTENT\n"}}],
                     tester=[_tester("PASS")])
    run_dir, _ = _run(harness)
    assert "SECRET-LIKE-CONTENT" not in (run_dir / "run.json").read_text()
    assert "SECRET-LIKE-CONTENT" not in (run_dir / "events.jsonl").read_text()
    assert "SECRET-LIKE-CONTENT" in (_store_of(harness, run_dir) / "after" / "pkg" / "feature.ts").read_text()
