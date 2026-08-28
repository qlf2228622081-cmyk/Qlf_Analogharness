# Tasks

## Workstream

- `name`: IOT single-repository restructure
- `owner`: Codex
- `status`: active

## DAG

| task_id | title | status | depends_on | target | artifact | verify |
|---|---|---|---|---|---|---|
| T001 | Capture pre-migration invariants | completed | - | source dataset, GRPO, checkpoint | invariant test and source identity log | `python3 -m unittest tools.common.tests.test_workspace_invariants -v` |
| T002 | Build canonical DFCFC2 data layout | completed | T001 | `data/dfcfc2/modeling` | canonical records, inspector, CLI | DFCFC2 unit tests and `tools/data inspect-dfcfc2` |
| T003 | Import frozen GRPO, MAGICAL, and main harness | completed | T001,T002 | `tools/{analoggym-grpo,magical,main-harness}` | frozen source trees and runtime inputs | imported-toolchain and harness tests |
| T004 | Add stable paths and locked environment doctor | completed | T002,T003 | `tools/common`, `config` | resolver, lockfile, doctor | path/doctor tests and `tools/doctor` |
| T005 | Create the supported DFCFC2 L0-L6 launcher | completed | T002,T003,T004 | `tools/main-harness/bin/run-dfcfc2` | portable manifest, launcher, and integration tests | launcher tests; live L0-L6 remains T008 hard gate |
| T006 | Consolidate applications and optional tools | completed | T003,T005 | `apps`, `tools/integrations`, `tools/design` | final application/tool paths | backend/frontend/site tests and builds |
| T007 | Write current documentation and memory | completed | T004,T006 | `docs`, `memory`, `AGENTS.md` | current guidance and durable memory | link and legacy-path lint |
| T008 | Pass the pre-deletion verification gate | completed | T002,T003,T004,T005,T006,T007 | replacement paths | signed verification evidence | full test, data, web, L0-L6 dry-run, and nested-Git gates |
| T009 | Remove legacy trees and worktrees | completed | T008 | legacy roots and registered worktrees | approved final tree | final tree, worktree, and nested-Git checks |
| T010 | Final regression and completion review | completed | T009 | repository root | completion evidence | acceptance-criteria review and full regression suite |
| T011 | Normalize EDA version contract residuals | completed | T010 | EDA configs and runtime wrappers | unified Magic/PEX version contract | EDA contract test, harness tests, doctor, and DFCFC2 dry-run |
| T012 | Expand README as project entrypoint | completed | T011 | `README.md` | README explaining Agent, EDA chain, environment, L0-L6, and failure routing | README contract test, common tests, doctor, and DFCFC2 dry-run |
| T013 | Rewrite app-level READMEs | completed | T012 | `apps/` | app overview and per-app README files | apps README contract test, common tests, app tests, and app builds |
