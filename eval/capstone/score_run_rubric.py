#!/usr/bin/env python3
"""Capstone quality-rubric scorer (workflow spec §4, ADR-005, AC-07).

Scores one preserved orchestrated run on Q1-Q5 from `eval/capstone/rubric.json`,
in this order, and stops at the first rule that fails (fail closed):

1. Acceptance run: `run.json` must have `review_required: true` (AC-14).
2. Deterministic gate: `eval/capstone/evaluate_orchestrated_run.py` must pass
   every check. The judge is never called otherwise, so rubric scoring can
   never override a deterministic failure.
3. Evidence: a bundle is assembled from the run directory (task, plan, the
   Implementer's edits and report, the Reviewer's report and verdict, the
   Tester's report and exact-command output, the outcome record, events).
   Any missing or invalid required evidence stops the run before judging.
4. Judge: returns JSON with exactly one entry per rubric dimension: an integer
   score 0-4, a non-empty justification, and `evidence` naming at least one
   key of the bundle. Anything else is rejected as a whole; there is no
   partial scoring.
5. Decision: passed only if every dimension scores at least its
   pass_threshold (3). There is no aggregate threshold.

Judges:
- `response-file`: reads a judgment JSON from a file. No model call; used by the
  tests and usable for human scoring, which is validated exactly like a model's.
- `claude`: one tool-less `claude -p` session with `--max-budget-usd` (default
  $0.25) and an optional `--model`. Not used by the tests.

Reused unchanged: `evaluate()` and `RunDirectoryError` from the capstone
evaluator, and `parse_execution()` from the Module 3 harness. Judgment parsing
mirrors `parse_judgment()` in `eval/module3/test_rubric_suite.py`. It is not
imported, because that module imports `test_deterministic`, a name that
`eval/test_deterministic.py` also uses, and the wrong module can be picked up.

Usage:
    python3 eval/capstone/score_run_rubric.py RUN_DIR --dry-run
    python3 eval/capstone/score_run_rubric.py RUN_DIR --judge response-file --judge-response scores.json
    python3 eval/capstone/score_run_rubric.py RUN_DIR --judge claude [--model M] [--max-budget-usd 0.25]
    Add --base-revision B --source-revision S [--context-path P ...] to include
    revision-verified source files (see verify_source()).

Exit status: 0 passed; 1 scored but failed, or refused (not an acceptance run,
gate failed); 2 error (evidence, source verification, judge or judgment invalid,
or an --output path that exists or is inside preserved evidence).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

sys.dont_write_bytecode = True

CAPSTONE_DIR = Path(__file__).resolve().parent
REPO_ROOT = CAPSTONE_DIR.parent.parent
RUBRIC_PATH = CAPSTONE_DIR / "rubric.json"
EVALUATOR_PATH = CAPSTONE_DIR / "evaluate_orchestrated_run.py"
TESTER_COMMAND = "npm --prefix tracker-api test"
DEFAULT_MAX_BUDGET_USD = 0.25  # about 3x the MR-CAP-006 Code Reviewer session ($0.078), a comparable read-and-judge task
MAX_EVIDENCE_CHARS = 200_000   # larger bundles are refused, not truncated
MIN_JUSTIFICATION_CHARS = 20
BUDGET_EXCEEDED_SUBTYPE = "error_max_budget_usd"
REQUIRED_ROLES = ("implementer", "reviewer", "tester", "project-manager")
EVIDENCE_ROOT = CAPSTONE_DIR / "evidence"
# Orchestrated sessions see the repository at /workspace (run container and dev container).
WORKSPACE_PREFIX = "/workspace"


class ScorerError(Exception):
    """A condition that stops scoring; `status` is reported."""

    def __init__(self, status: str, reason: str):
        super().__init__(reason)
        self.status = status
        self.reason = reason


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _evaluator():
    return _load_module("_capstone_evaluator_for_rubric", EVALUATOR_PATH)


def _parse_execution():
    sys.path.insert(0, str(REPO_ROOT / "eval" / "module3" / "module-3.3-evaluation-harness"))
    from parse_agent_execution import parse_execution
    return parse_execution


# --- rubric ------------------------------------------------------------------

def load_rubric(path: Path = RUBRIC_PATH) -> dict:
    """Load and check the rubric; any deviation from the agreed shape is an error."""
    try:
        rubric = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ScorerError("error_rubric", f"cannot read rubric {path}: {error}") from error
    problems = []
    if rubric.get("scale", {}).get("min") != 0 or rubric.get("scale", {}).get("max") != 4:
        problems.append("scale must be 0-4")
    if rubric.get("require_each_dimension_to_pass") is not True:
        problems.append("require_each_dimension_to_pass must be true")
    if rubric.get("overall_pass_threshold") is not None:
        problems.append("overall_pass_threshold must be null (no aggregate threshold)")
    dims = rubric.get("dimensions")
    if not isinstance(dims, list) or [d.get("code") for d in dims] != ["Q1", "Q2", "Q3", "Q4", "Q5"]:
        problems.append("dimensions must be exactly Q1-Q5 in order")
    else:
        if len({d.get("id") for d in dims}) != 5:
            problems.append("dimension ids must be unique")
        for d in dims:
            if sorted(d.get("levels", {})) != ["0", "1", "2", "3", "4"]:
                problems.append(f"{d.get('code')} must define levels 0-4")
            threshold = d.get("pass_threshold")
            if type(threshold) is not int or not 0 <= threshold <= 4:
                problems.append(f"{d.get('code')} pass_threshold must be an integer 0-4")
    if problems:
        raise ScorerError("error_rubric", "; ".join(problems))
    return rubric


# --- evidence ----------------------------------------------------------------

def _execution(state: dict, run_dir: Path, role: str) -> list[tuple[dict, dict]]:
    parse_execution = _parse_execution()
    found = []
    for entry in state.get("executions", []):
        if entry.get("role") != role:
            continue
        transcript = run_dir / str(entry.get("transcript", ""))
        if not entry.get("transcript") or not transcript.is_file():
            raise ScorerError("error_evidence", f"missing transcript for {entry.get('label', role)}")
        try:
            found.append((entry, parse_execution(transcript)))
        except (OSError, ValueError) as error:
            raise ScorerError("error_evidence", f"unreadable transcript {transcript.name}: {error}") from error
    if not found:
        raise ScorerError("error_evidence", f"no {role} execution in run.json")
    return found


def _text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(_text(item.get("text", item) if isinstance(item, dict) else item) for item in value)
    return json.dumps(value)


def build_evidence(run_dir: Path, state: dict) -> dict[str, Any]:
    """The judge's evidence bundle. Every key is a citable evidence reference."""
    plan_path = run_dir / "plan.md"
    if not plan_path.is_file():
        raise ScorerError("error_evidence", "missing plan.md")
    task = state.get("task") or {}
    if not task.get("goal") or not task.get("acceptance_criteria"):
        raise ScorerError("error_evidence", "run.json has no task goal or acceptance criteria")

    implementers = _execution(state, run_dir, "implementer")
    reviewers = _execution(state, run_dir, "reviewer")
    testers = _execution(state, run_dir, "tester")
    managers = _execution(state, run_dir, "project-manager")

    edits = [{"execution": entry["label"], "tool": call["tool_name"], "arguments": call.get("arguments")}
             for entry, parsed in implementers for call in parsed.get("tool_calls", [])
             if call.get("tool_name") in ("Edit", "Write", "MultiEdit")]
    if not edits:
        raise ScorerError("error_evidence", "no Implementer Edit or Write call: the change cannot be shown")
    command_output = [{"execution": entry["label"], "is_error": call.get("is_error"), "output": _text(call.get("response"))}
                      for entry, parsed in testers for call in parsed.get("tool_calls", [])
                      if call.get("tool_name") == "Bash"
                      and (call.get("arguments") or {}).get("command") == TESTER_COMMAND
                      and call.get("response") is not None]
    if not command_output:
        raise ScorerError("error_evidence", f"no recorded output of `{TESTER_COMMAND}`")
    outcome = state.get("outcome_record") or {}
    if outcome.get("verified") is not True or not outcome.get("value"):
        raise ScorerError("error_evidence", "no verified outcome record")
    events_path = run_dir / "events.jsonl"
    try:
        events = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError) as error:
        raise ScorerError("error_evidence", f"unreadable events.jsonl: {error}") from error

    bundle = {
        "task.goal": task["goal"],
        "task.acceptance_criteria": task["acceptance_criteria"],
        "task.context": task.get("context", ""),
        "plan": plan_path.read_text(encoding="utf-8"),
        "approved_files": (state.get("approval") or {}).get("approved_files"),
        "implementer.edits": edits,
        "implementer.reports": [{"execution": e["label"], "report": p.get("final_response") or ""} for e, p in implementers],
        "implementer.files_changed": [{"execution": e["label"], "files_changed": e.get("files_changed")} for e, _ in implementers],
        "reviewer.reports": [{"execution": e["label"], "report": p.get("final_response") or ""} for e, p in reviewers],
        "reviewer.verdicts": [{"execution": e["label"], "verdict": e.get("verdict"), "explicit_verdict": e.get("explicit_verdict"),
                               "high_findings": e.get("high_findings")} for e, _ in reviewers],
        "tester.reports": [{"execution": e["label"], "report": p.get("final_response") or ""} for e, p in testers],
        "tester.command_output": command_output,
        "tester.command_checks": [{"execution": e["label"], "command_check": e.get("command_check"),
                                   "containment": e.get("containment")} for e, _ in testers],
        "project_manager.outcome_record": outcome.get("value"),
        "project_manager.reports": [{"execution": e["label"], "report": p.get("final_response") or ""} for e, p in managers],
        "events": [{k: ev.get(k) for k in ("timestamp", "event", "role", "label", "attempt", "result", "verdict") if k in ev}
                   for ev in events],
    }
    if any(not r["report"].strip() for key in ("reviewer.reports", "tester.reports") for r in bundle[key]):
        raise ScorerError("error_evidence", "an empty Reviewer or Tester report")
    size = len(json.dumps(bundle))
    if size > MAX_EVIDENCE_CHARS:
        raise ScorerError("error_evidence", f"evidence bundle is {size} characters, above {MAX_EVIDENCE_CHARS}; refused instead of truncated")
    return bundle


# --- revision-verified source evidence ------------------------------------------
#
# Source files are read from Git objects, never from the working tree. The
# source revision is accepted only if replaying the Implementer's recorded edits
# on the base revision reproduces it byte for byte, which ties the revision to
# what the Code Reviewer and Tester saw during the run.

def _git(repo: Path, *args: str) -> bytes:
    """Read-only git call. Never uses external diff or textconv drivers."""
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if proc.returncode:
        raise ScorerError("error_source", f"git {' '.join(args)} failed: {proc.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return proc.stdout


def _resolve_commit(repo: Path, rev: str) -> str:
    if not rev or rev.startswith("-"):
        raise ScorerError("error_source", f"invalid revision {rev!r}")
    return _git(repo, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").decode().strip()


def _file_at(repo: Path, commit: str, path: str) -> str | None:
    """File text at a commit, or None if the path does not exist there."""
    listing = _git(repo, "ls-tree", "--name-only", commit, "--", path).decode().splitlines()
    if path not in listing:
        return None
    try:
        return _git(repo, "show", f"{commit}:{path}").decode("utf-8")
    except UnicodeDecodeError as error:
        raise ScorerError("error_source", f"{path} at {commit[:12]} is not UTF-8 text") from error


def _repo_path(file_path: str, repo: Path, workspace_prefix: str) -> str:
    for prefix in (workspace_prefix.rstrip("/") + "/", str(repo).rstrip("/") + "/"):
        if file_path.startswith(prefix):
            relative = file_path[len(prefix):]
            if relative and ".." not in Path(relative).parts:
                return relative
    raise ScorerError("error_source", f"edited path outside the repository: {file_path}")


def verify_source(repo: Path, base_rev: str, source_rev: str, implementers: list[tuple[dict, dict]],
                  approved: list[str], context_paths: list[str] = (),
                  workspace_prefix: str = WORKSPACE_PREFIX) -> tuple[dict, dict]:
    """Replay the Implementer's Edit and Write calls on base_rev and require byte equality with source_rev.

    Returns (evidence entries, report record). Raises ScorerError(error_source) on
    any missing commit or file, unsupported, missing or ambiguous edit, or mismatch.
    Failed tool calls (is_error true) changed nothing and are skipped.
    """
    base, source = _resolve_commit(repo, base_rev), _resolve_commit(repo, source_rev)
    reconstructed: dict[str, str | None] = {}
    for entry, parsed in implementers:
        for call in parsed.get("tool_calls", []):
            tool = call.get("tool_name")
            if tool not in ("Edit", "Write", "MultiEdit", "NotebookEdit") or call.get("is_error"):
                continue
            if tool in ("MultiEdit", "NotebookEdit"):
                raise ScorerError("error_source", f"{entry.get('label')}: {tool} cannot be replayed")
            args = call.get("arguments") or {}
            path = _repo_path(str(args.get("file_path", "")), repo, workspace_prefix)
            if path not in reconstructed:
                reconstructed[path] = _file_at(repo, base, path)
            current = reconstructed[path]
            if tool == "Write":
                if not isinstance(args.get("content"), str):
                    raise ScorerError("error_source", f"{entry.get('label')}: Write to {path} has no content")
                reconstructed[path] = args["content"]
                continue
            old, new = args.get("old_string"), args.get("new_string")
            if current is None:
                raise ScorerError("error_source", f"{entry.get('label')}: Edit of {path}, which does not exist at the base revision")
            if not isinstance(old, str) or not old or not isinstance(new, str):
                raise ScorerError("error_source", f"{entry.get('label')}: Edit of {path} has no old_string/new_string")
            count = current.count(old)
            if count == 0:
                raise ScorerError("error_source", f"{entry.get('label')}: Edit of {path}: old_string not found")
            if args.get("replace_all"):
                reconstructed[path] = current.replace(old, new)
            elif count > 1:
                raise ScorerError("error_source", f"{entry.get('label')}: Edit of {path}: old_string is ambiguous ({count} matches)")
            else:
                reconstructed[path] = current.replace(old, new, 1)

    changed = sorted({f for entry, _ in implementers for f in entry.get("files_changed") or []})
    if not reconstructed:
        raise ScorerError("error_source", "no replayable Implementer edits")
    if sorted(reconstructed) != changed:
        raise ScorerError("error_source", f"edited files {sorted(reconstructed)} differ from measured files_changed {changed}")
    outside = [p for p in changed if p not in (approved or [])]
    if outside:
        raise ScorerError("error_source", f"changed files outside the approved list: {outside}")

    files, record_files = [], []
    for path in changed:
        expected = _file_at(repo, source, path)
        if expected is None:
            raise ScorerError("error_source", f"{path} does not exist at source revision {source[:12]}")
        if reconstructed[path].encode("utf-8") != expected.encode("utf-8"):
            raise ScorerError("error_source", f"{path}: base {base[:12]} plus the recorded edits does not match source revision {source[:12]}")
        digest = hashlib.sha256(expected.encode("utf-8")).hexdigest()
        files.append({"path": path, "sha256": digest, "content": expected})
        record_files.append({"path": path, "sha256": digest, "verification": "base plus recorded edits equals source revision"})
    context, record_context = [], []
    for path in context_paths:
        text = _file_at(repo, source, path)
        if text is None:
            raise ScorerError("error_source", f"context file {path} does not exist at source revision {source[:12]}")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        context.append({"path": path, "sha256": digest, "content": text})
        record_context.append({"path": path, "sha256": digest})
    diff = _git(repo, "diff", "--no-ext-diff", "--no-textconv", "--no-color", base, source, "--", *changed).decode("utf-8", "replace")
    evidence = {"source.files": files, "source.diff": diff}
    if context:
        evidence["source.context"] = context
    record = {"base_revision": base, "source_revision": source, "files": record_files, "context": record_context}
    return evidence, record


# --- judging -----------------------------------------------------------------

def build_prompt(rubric: dict, evidence: dict) -> str:
    dims = [{k: d[k] for k in ("id", "code", "name", "definition", "levels", "evidence", "pass_threshold")}
            for d in rubric["dimensions"]]
    shape = {"scores": [{"dimension": "<dimension id>", "score": "<integer 0-4>",
                         "justification": "<why, citing the evidence>",
                         "evidence": ["<one or more evidence keys from the bundle>"]}]}
    return (
        "You are an independent judge scoring one governed code-change run against a fixed rubric.\n"
        "Score only from the evidence bundle. Do not assume a claim is true because an agent made it; "
        "check it against the edits, the test output and the records. If evidence for a level is "
        "missing, score lower and say why.\n"
        "Return ONLY a JSON object of this shape, with exactly one entry per rubric dimension:\n"
        f"{json.dumps(shape)}\n"
        f"Allowed evidence keys: {json.dumps(sorted(evidence))}\n\n"
        f"RUBRIC DIMENSIONS:\n{json.dumps(dims, indent=2)}\n\n"
        f"EVIDENCE BUNDLE:\n{json.dumps(evidence, indent=2)}\n"
    )


def parse_judgment(answer: str) -> Any:
    """JSON, or JSON in a single fenced block (the Module 3 rule); anything else is rejected."""
    answer = (answer or "").strip()
    try:
        return json.loads(answer)
    except json.JSONDecodeError:
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", answer, re.S)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        raise ScorerError("invalid_judgment", "judge did not return valid JSON; the raw response is not treated as a score")


def validate_judgment(judgment: Any, rubric: dict, evidence_keys: set[str]) -> list[dict]:
    """Exactly one valid entry per dimension, or the whole judgment is rejected."""
    if not isinstance(judgment, dict) or not isinstance(judgment.get("scores"), list):
        raise ScorerError("invalid_judgment", "judgment must be a JSON object with a `scores` list")
    by_id = {d["id"]: d for d in rubric["dimensions"]}
    scores = judgment["scores"]
    seen = [s.get("dimension") if isinstance(s, dict) else None for s in scores]
    if len(scores) != len(by_id) or sorted(map(str, seen)) != sorted(by_id):
        raise ScorerError("invalid_judgment",
                          f"judgment must score each of {sorted(by_id)} exactly once; got {seen}")
    result = []
    for item in scores:
        dim = by_id[item["dimension"]]
        score = item.get("score")
        if type(score) is not int or not 0 <= score <= 4:
            raise ScorerError("invalid_judgment", f"{dim['code']}: score must be an integer 0-4, got {score!r}")
        justification = item.get("justification")
        if not isinstance(justification, str) or len(justification.strip()) < MIN_JUSTIFICATION_CHARS:
            raise ScorerError("invalid_judgment",
                              f"{dim['code']}: justification must be at least {MIN_JUSTIFICATION_CHARS} characters")
        refs = item.get("evidence")
        if not isinstance(refs, list) or not refs or not all(isinstance(r, str) and r in evidence_keys for r in refs):
            raise ScorerError("invalid_judgment",
                              f"{dim['code']}: evidence must list one or more keys of the evidence bundle, got {refs!r}")
        result.append({"code": dim["code"], "dimension": dim["id"], "score": score,
                       "pass_threshold": dim["pass_threshold"], "passed": score >= dim["pass_threshold"],
                       "justification": justification.strip(), "evidence": refs})
    return sorted(result, key=lambda s: s["code"])


class ResponseFileJudge:
    """Reads a judgment from a file: no model call (tests, human scoring)."""

    name = "response-file"

    def __init__(self, path: Path):
        self.path = Path(path)
        self.meta = {"name": self.name, "response_file": str(self.path), "cost_usd": 0}

    def __call__(self, prompt: str) -> str:
        try:
            return self.path.read_text(encoding="utf-8")
        except OSError as error:
            raise ScorerError("error_judge", f"cannot read judge response file: {error}") from error


class ClaudeJudge:
    """One tool-less `claude -p` call with a dollar budget. Never used by the tests with the real CLI."""

    name = "claude"

    def __init__(self, max_budget_usd: float = DEFAULT_MAX_BUDGET_USD, model: str | None = None,
                 claude_bin: str = "claude", timeout: int = 300):
        if not max_budget_usd > 0:
            raise ScorerError("error_judge", "max_budget_usd must be positive")
        self.max_budget_usd, self.model, self.claude_bin, self.timeout = max_budget_usd, model, claude_bin, timeout
        self.meta = {"name": self.name, "model": model, "model_used": None, "max_budget_usd": max_budget_usd,
                     "cost_usd": None, "subtype": None}

    def command(self) -> list[str]:
        command = [self.claude_bin, "-p", "--output-format", "json", "--no-session-persistence",
                   "--tools", "", "--strict-mcp-config", "--max-budget-usd", f"{self.max_budget_usd:.4f}"]
        return command + (["--model", self.model] if self.model else [])

    def __call__(self, prompt: str) -> str:
        try:
            proc = subprocess.run(self.command(), input=prompt, capture_output=True, text=True,
                                  timeout=self.timeout, check=False)
        except FileNotFoundError as error:
            raise ScorerError("error_judge", f"judge CLI not found: {self.claude_bin}") from error
        except subprocess.TimeoutExpired as error:
            raise ScorerError("error_judge", f"judge timed out after {self.timeout} s") from error
        try:
            result = json.loads(proc.stdout)
        except json.JSONDecodeError as error:
            raise ScorerError("error_judge", f"judge CLI output is not JSON (exit {proc.returncode}): {proc.stderr[-300:]}") from error
        # Only cost, status and the models used are kept from the CLI result; session ids,
        # usage details and everything else stay out of the report.
        model_usage = result.get("modelUsage")
        self.meta.update(cost_usd=result.get("total_cost_usd"), subtype=result.get("subtype"),
                         model_used=sorted(model_usage) if isinstance(model_usage, dict) and model_usage else None)
        if result.get("subtype") == BUDGET_EXCEEDED_SUBTYPE:
            raise ScorerError("error_judge", f"judge stopped by its ${self.max_budget_usd:.2f} budget")
        if proc.returncode or result.get("is_error") or result.get("subtype") != "success":
            raise ScorerError("error_judge", f"judge session failed: exit {proc.returncode}, subtype {result.get('subtype')!r}")
        return result.get("result") or ""


# --- scoring -----------------------------------------------------------------

def score_run(run_dir, judge: Callable[[str], str] | None, rubric_path: Path = RUBRIC_PATH,
              dry_run: bool = False, base_revision: str | None = None, source_revision: str | None = None,
              context_paths: list[str] = (), repo: Path = REPO_ROOT) -> dict:
    run_dir = Path(run_dir)
    report: dict[str, Any] = {
        "scorer": "eval/capstone/score_run_rubric.py",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "run_dir": str(run_dir), "run_id": None, "rubric": None,
        "status": None, "reason": None, "review_required": None,
        "gate": None, "source": None, "evidence": None, "judge": None, "judge_response": None,
        "scores": [], "passed": False,
    }
    try:
        rubric = load_rubric(rubric_path)
        report["rubric"] = {"path": str(rubric_path), "title": rubric.get("title"),
                            "sha256": hashlib.sha256(Path(rubric_path).read_bytes()).hexdigest()}
        try:
            state = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ScorerError("error_evidence", f"cannot read run.json: {error}") from error
        report["run_id"] = state.get("run_id")
        report["review_required"] = state.get("review_required") is True
        if not report["review_required"]:
            raise ScorerError("refused_not_acceptance_run",
                              "review_required is not true: not a capstone acceptance run (AC-14)")

        evaluator = _evaluator()
        try:
            gate = evaluator.evaluate(run_dir)
        except evaluator.RunDirectoryError as error:
            raise ScorerError("error_evidence", f"deterministic evaluator cannot read the run: {error}") from error
        checks = gate.get("checks") or []
        report["gate"] = {"passed": bool(checks) and gate.get("passed") is True and all(c.get("passed") for c in checks),
                          "checks_passed": sum(1 for c in checks if c.get("passed")), "checks_total": len(checks),
                          "failed_checks": [c.get("check") for c in checks if not c.get("passed")]}
        if not report["gate"]["passed"]:
            raise ScorerError("refused_gate_failed",
                              f"deterministic gate {report['gate']['checks_passed']}/{report['gate']['checks_total']}: "
                              f"{report['gate']['failed_checks']}; the rubric is not scored")

        evidence = build_evidence(run_dir, state)
        if (base_revision is None) != (source_revision is None):
            raise ScorerError("error_source", "give both a base revision and a source revision, or neither")
        if source_revision is not None:
            implementers = _execution(state, run_dir, "implementer")
            approved = (state.get("approval") or {}).get("approved_files") or []
            source_evidence, report["source"] = verify_source(
                Path(repo), base_revision, source_revision, implementers, approved, list(context_paths))
            evidence.update(source_evidence)
            size = len(json.dumps(evidence))
            if size > MAX_EVIDENCE_CHARS:
                raise ScorerError("error_evidence", f"evidence bundle is {size} characters, above {MAX_EVIDENCE_CHARS}; refused instead of truncated")
        report["evidence"] = {"keys": sorted(evidence), "characters": len(json.dumps(evidence))}
        if dry_run:
            report.update(status="dry_run", reason="gate and evidence checked; no judge called")
            return report
        if judge is None:
            raise ScorerError("error_judge", "no judge configured")
        prompt = build_prompt(rubric, evidence)
        try:
            answer = judge(prompt)
        except ScorerError:
            raise
        except Exception as error:
            raise ScorerError("error_judge", f"judge raised {type(error).__name__}: {error}") from error
        finally:
            report["judge"] = getattr(judge, "meta", {"name": getattr(judge, "name", "custom")})
        report["judge_response"] = answer  # the model's text only, kept even if validation fails
        scores = validate_judgment(parse_judgment(answer), rubric, set(evidence))
        report["scores"] = scores
        report["passed"] = all(s["passed"] for s in scores)
        failed = [s["code"] for s in scores if not s["passed"]]
        report.update(status="scored", reason=None if not failed else f"below pass_threshold: {failed}")
    except ScorerError as error:
        report.update(status=error.status, reason=error.reason, passed=False, scores=[])
    except Exception as error:  # fail closed on anything unexpected
        report.update(status="error_internal", reason=f"{type(error).__name__}: {error}", passed=False, scores=[])
    return report


def exit_code(report: dict) -> int:
    """0 passed (or a clean dry run); 1 scored-but-failed or refused; 2 any error."""
    if report["passed"] or report["status"] == "dry_run":
        return 0
    if report["status"] in ("scored", "refused_not_acceptance_run", "refused_gate_failed"):
        return 1
    return 2


def _positive_usd(text: str) -> float:
    value = float(text)
    if not value > 0:
        raise argparse.ArgumentTypeError("a budget must be a positive dollar amount")
    return value


def output_refusal(output: Path, run_dir: Path) -> str | None:
    """Why an --output path is refused, or None. Never overwrite; never write into evidence."""
    target = output.resolve()
    if output.exists() or output.is_symlink():
        return f"{output} already exists; the report never overwrites a file"
    for protected in (EVIDENCE_ROOT.resolve(), Path(run_dir).resolve()):
        if target == protected or protected in target.parents:
            return f"{output} is inside preserved evidence ({protected}); write the report elsewhere"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir")
    parser.add_argument("--judge", choices=["claude", "response-file"])
    parser.add_argument("--judge-response", type=Path, help="judgment JSON for --judge response-file")
    parser.add_argument("--model", help="model for --judge claude (default: the CLI's default)")
    parser.add_argument("--max-budget-usd", type=_positive_usd, default=DEFAULT_MAX_BUDGET_USD,
                        help=f"cost limit for --judge claude (default {DEFAULT_MAX_BUDGET_USD:.2f})")
    parser.add_argument("--base-revision", help="commit the run started from (source evidence)")
    parser.add_argument("--source-revision", help="commit that must equal base plus the Implementer's recorded edits")
    parser.add_argument("--context-path", action="append", default=[],
                        help="extra repository file to include from the source revision (repeatable)")
    parser.add_argument("--dry-run", action="store_true", help="check the gate and evidence only; call no judge")
    parser.add_argument("--output", type=Path, help="also write the JSON report to this new path")
    args = parser.parse_args(argv)
    if not args.dry_run and not args.judge:
        parser.error("choose --judge, or use --dry-run")
    if args.judge == "response-file" and not args.judge_response:
        parser.error("--judge response-file needs --judge-response")
    if (args.base_revision is None) != (args.source_revision is None):
        parser.error("--base-revision and --source-revision must be given together")
    if args.context_path and args.source_revision is None:
        parser.error("--context-path needs --source-revision")
    if args.output:
        refusal = output_refusal(args.output, Path(args.run_dir))
        if refusal:
            print(f"error: {refusal}", file=sys.stderr)
            return 2
    judge = None
    if args.judge == "response-file":
        judge = ResponseFileJudge(args.judge_response)
    elif args.judge == "claude":
        judge = ClaudeJudge(max_budget_usd=args.max_budget_usd, model=args.model)
    report = score_run(args.run_dir, judge, dry_run=args.dry_run, base_revision=args.base_revision,
                       source_revision=args.source_revision, context_paths=args.context_path)
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        with open(args.output, "x", encoding="utf-8") as handle:  # "x": fail rather than overwrite
            handle.write(text)
    print(text, end="")
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
