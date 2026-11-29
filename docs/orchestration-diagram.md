# Orchestration Diagram

The governed MarketRadar change pipeline as implemented in `scripts/orchestrate.py` and launched by `scripts/run-orchestration.sh`.
- **Scope, acceptance criteria and exact behaviour:** `docs/capstone/workflow-spec.md` §2.
- **Per-role grants:** `docs/routing-and-tool-grant-map.md`.

The earlier version of this file was the course template, a handoff-validator and path-routing sample. Its history stays in Git (commit `deb4c6a`), and those steps are recorded in ADR-001 and ADR-002.

```mermaid
flowchart TD
    classDef agent fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef det fill:#f1f5f9,stroke:#475569,color:#0f172a
    classDef human fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef stop fill:#fee2e2,stroke:#b91c1c,color:#0f172a

    T[/"Task file<br/>task_id, goal, acceptance criteria"/]:::human

    subgraph RC["Dedicated run container: scripts/run-orchestration.sh, one per command<br/>workspace rw, .git ro, uid 65534 firewall, CAP_NET_ADMIN dropped"]
        P["Planner"]:::agent
        PP["Parse ### Files<br/>hash plan.md (SHA-256)<br/>record budget limits"]:::det
        AW(["awaiting_approval"]):::det
        AC["Approval re-check<br/>plan hash, file list,<br/>review flag, limits unchanged"]:::det
        I["Implementer"]:::agent
        FS1["File-scope snapshot<br/>only approved files changed?"]:::det
        R["Code Reviewer<br/>(--review; required for acceptance runs)"]:::agent
        RV["Parse verdict<br/>High finding, REJECT or no verdict = REJECT"]:::det
        TE["Tester<br/>exact: npm --prefix tracker-api test"]:::agent
        CS["Contained test shell<br/>uid 65534, minimal env,<br/>network blocked"]:::det
        TC["Tester checks<br/>result parse, exact-command check,<br/>containment record, snapshot"]:::det
        PM["Project Manager"]:::agent
        RB["Outcome read-back<br/>storage read_entry as orchestrator"]:::det
    end

    H{{"Human approves the plan<br/>orchestrate.py approve<br/>(agents blocked by hook)"}}:::human
    DONE(["complete"]):::det
    ESC(["escalated: human review"]):::stop
    FAIL(["failed: session did not complete"]):::stop

    T --> P --> PP --> AW --> H --> AC --> I --> FS1
    FS1 -- "review planned" --> R --> RV
    FS1 -- "no review" --> TE
    RV -- "APPROVE" --> TE
    RV -- "REJECT, attempts left" --> I
    TE --> CS --> TC
    TC -- "PASS" --> PM --> RB --> DONE
    TC -- "FAIL, attempts left" --> I

    PP -. "planner changed files / no file list" .-> ESC
    FS1 -. "file outside approved list" .-> ESC
    RV -. "REJECT at --max-attempts" .-> ESC
    TC -. "unauthorized command, PASS without exact command,<br/>missing or refused containment, network not blocked,<br/>FAIL at --max-attempts" .-> ESC
    RC -. "cost budget hit (per step or per run)" .-> ESC
    RC -. "non-zero exit, error, 900 s step timeout" .-> FAIL
```

**Legend:**

| Style | Meaning |
|---|---|
| Blue | Agent step: a headless `claude -p --agent <role>` session with its own tool grant, budget and `AGENT_ROLE` |
| Grey | Deterministic step in `scripts/orchestrate.py` or `scripts/contained_test_shell.py`; no model call |
| Amber | Human step |
| Red | Terminal status that stops the run for a human |

## MCP servers

Each agent session loads only the project's two MCP servers (`--strict-mcp-config`, `.mcp.json`). The servers authorize on `AGENT_ROLE` (`mcp-servers/*/allow-list.json`) and audit every call to the run's `mcp-audit/` directory.

```mermaid
flowchart LR
    classDef agent fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef det fill:#f1f5f9,stroke:#475569,color:#0f172a
    classDef store fill:#ecfdf5,stroke:#047857,color:#0f172a

    P["Planner"]:::agent
    I["Implementer"]:::agent
    R["Code Reviewer"]:::agent
    TE["Tester"]:::agent
    PM["Project Manager"]:::agent
    O["Orchestrator<br/>(scripts/orchestrate.py)"]:::det

    RET[("retrieval MCP<br/>retrieve, ceiling internal<br/>vector, keyword fallback")]:::store
    STO[("storage MCP<br/>SQLite store in the runs directory")]:::store

    P -- retrieve --> RET
    I -- retrieve --> RET
    R -- retrieve --> RET
    TE -- retrieve --> RET
    I -- write_entry --> STO
    PM -- "write_entry task-outcome/TASK_ID" --> STO
    O -- "read_entry (outcome read-back)" --> STO
```

The Project Manager has no retrieval grant, and the orchestrator performs no retrieval.

## Human checkpoints

| Checkpoint | Trigger | Enforcement |
|---|---|---|
| Plan approval | Every run stops at `awaiting_approval` after the Planner | `orchestrate.py approve` binds the approval to the plan's SHA-256, file list, review flag and cost limits. `run` refuses if any of them changed. `scripts/enforce_approval_gate.py` denies any agent tool call that would record an approval. |
| Escalation review | Any `escalated` status (dotted edges above) | The run stops; no further role starts |
| Merge | Outside the pipeline | The pipeline never commits. A human commits after review, and CI gates apply. |
