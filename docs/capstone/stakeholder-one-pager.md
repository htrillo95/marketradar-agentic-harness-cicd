# MarketRadar: Safer AI-Assisted Code Changes

**December 2026**

### The problem

AI agents can make small code changes quickly, but their work still needs checking. An agent may edit the wrong file or report a test result it never obtained. In our third run, an agent used an unapproved test command, and we found out only afterwards.

### What we built

A supervised process for small changes to the MarketRadar backend. Five AI agents plan, change, review, test and record the work, each with only the tools its role needs. A person approves the exact plan before any file changes, and an automated checker scores every run against 13 rules.

### Results

*Measured, unless marked owner-reported.*

- The checker flagged process violations in three consecutive runs (10, 9 and 8 of 13). After three rounds of fixes, the next three runs all scored 13 of 13, including a task written before it was run.
- Human review caught a reviewer mistake that the automated quality check missed. As a result, one of the two quality-scored runs failed our quality bar; the other passed.
- Setup and verification from the public repository took 6 minutes 54 seconds, without credentials or a new agent run.

### Hours, defects and dollars

- **Hours saved: not measured.** We have no record of how long these tasks take by hand.
- **Defects avoided: counted as process problems caught, not shipped bugs.** Process violations appeared in 3 of 3 runs before the fixes and 0 of 3 after. A test-setup fault that broke 2 of 43 tests was fixed before live use (owner-reported).
- **Dollars recovered: none shown.** Runs cost $0.32–$0.85. The latest run ($0.32) cost about twice an earlier, simpler task ($0.15, owner-reported). The extra cost pays for review, testing and an audit trail.

### Risks managed

- **Unapproved changes:** nothing changes until a person approves the plan.
- **False test results:** only the approved test command counts, and it's checked against the run record.
- **Bad changes:** runs that fail or go out of scope are undone automatically. This was shown live after a test failure; the out-of-scope case is verified by automated tests.
- **Cost:** configured limits of $0.60 per agent session and $2.00 per run. A live budget stop hasn't been demonstrated.
- **Credentials:** tests run without credentials or internet access.

### Limits

- Seven live runs, each a different task.
- No production defect rate.
- The AI model changed partway through, so lower recent costs can't be credited to the process.

### Next steps

1. Time typical tasks done by hand, to measure hours saved.
2. Run the two remaining prepared tasks, an edge case and an adversarial case.
3. Fix the review weakness and re-check.
4. Pilot on real backlog tasks, tracking time, cost and bugs found after merge.
