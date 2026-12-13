# MathProve research records and verification

This is a mathematical workbench. Its optional local controller records goals, tasks, notes, counterexamples and verification results; it is not an engineering audit or approval system.

## Research state

`.mathprove/state.sqlite3` stores task metadata. `.mathprove/objects` keeps registered evidence copies identified by ordinary object IDs; `.mathprove/checkpoints` contains resumable summaries; `.mathprove/replays` contains compilation logs. Working artifacts stay in the research workspace.

Each mathematical goal has a revision ID such as `paper1:2`. The legacy `spec_hash` field carries this ID for compatibility with existing task JSON; it is not a content digest. A changed goal requires an explicit `revise` so tasks are not accidentally attached to a different theorem. Working notes and lemma drafts can be edited normally. Their byte changes do not cause hash failures or automatic reapproval. Registered copies remain historical; register the revised claim when its mathematical meaning changes.

The controller checks that referenced files exist and that required mathematical records are readable. It does not compare file, dependency, executable, log or event hashes. Old database column names remain readable without migrating or erasing research history.

## Optional workflow stages

| Stage | Mathematical purpose |
|---|---|
| spec | Compare the intended statement, assumptions and formal type |
| plan | Record an acyclic lemma graph and checked sources or an elementary-task explanation |
| candidate | Keep a candidate argument and visible unresolved objections |
| refutation | Record adverse tests, boundary cases and unresolved counterexamples |
| verify | Integrate research findings, or run Lean on the exact target |
| release | Summarize the recorded result and remaining limits; no extra human-signature gate |

These stages help a sustained project resume. A small proof need not initialize them. Reviewer names and result labels record mathematical judgments; they do not authenticate an institution, establish novelty or turn an informal argument into a formal proof.

### Optional strategy on a plan node

Plans without `proof_strategy` are unchanged. When present, the object needs `kind`, nonblank `parameters` and `boundary` text, and an `obligations` map. Its exact keys are `transport` and `return` for `bridge`; `coverage`, `correctness` and `termination` for `effective`; `upper`, `lower` and `alignment` for `comparison`. Each value names a direct `depends_on` node, not just a reachable ancestor. The same lemma may serve twice. The controller checks the references and acyclicity; the researcher checks that the lemmas suffice. See [proof strategies and plan example](proof-strategies.md).

## Lean and mathlib

Use current mutually compatible Lean/mathlib. Prepare or update a project with normal Lake commands, using current mathlib's required Lean toolchain. Do not independently replace that toolchain with an incompatible release. Existing versioned `lean-toolchain` or generated `lake-manifest.json` files are normal Lake metadata, not a requirement to freeze old versions forever. `stable`, `nightly`, moving branches, registry packages and local path dependencies are not rejected by MathProve.

For a single target, `verify <run>` executes `lake build` in the actual project and reuses `.lake`. It then generates a small audit theorem with the requested `expected_type`, applies the specified declaration, runs `lake env lean`, and reads its axiom report. No cold project copy, source fingerprint, dependency Git status, binary hash or log hash is required. Ordinary compilation does not need a repeated `--allow-build` acknowledgement.

The result records the full mathematical specification, actual Lean/Lake versions, command exit codes, logs, target-type result and axioms. `sorryAx` identifies an incomplete proof. Axiom dependencies outside `propext`, `Classical.choice`, `Quot.sound` are reported rather than treated as an unconditional proof. Legitimate macros, `elab`, `native_decide`, local libraries and other normal research techniques are not forbidden by a blanket source scan.

A result remains a historical record of the target that was checked. If the target or proof changes, run Lean again before claiming that the new result has been checked; the workbench does not enforce this through file hashes. A failed or absent actual check is not a formal success. Missing Lean does not stop informal research, literature work, CAS experiments or proof planning.

### Grouped formal targets

The [grouped spec](operations.md#lean-verification) replaces the three single-target fields beside `lean.project` with `lean.targets`. Each entry has `group`, `module`, `declaration` and `expected_type`. All are required in one project; declarations are unique across the nonempty list. Changing it requires `revise`. Review the type, definitions, hypotheses and non-vacuity independently of the solution. When consulting Comparator configurations, select targets manually: `challenge_module` may contain placeholders; import the `solution_module` that exposes the declaration. Do not infer the intended type from the answer. A wrapper checks a proof term against that type, not informal equivalence or an external Comparator replay.

`verify RUN` selects the full list. `verify RUN --group NAME` selects one exact group, even if it contains the entire list. The runner builds each selected module once in first-occurrence order with `lake build +Module.Name` using the existing cache, without dependency updates or a fallback whole-project build. A failed build affects that module's selected targets; continue with the other modules. For each declaration in a successful build, a separate wrapper imports only its specified module and uses `@declaration` at the full `expected_type`. `lake env lean` must yield one unambiguous `#print axioms` report for that wrapper. A timeout, wrong type, missing report, `sorryAx` or any axiom outside the allowed set fails the check.

### Receipts and coverage

The runner records one `lean_replay` (`mathprove.lean-group-replay.v9`) per grouped check, including failures. It binds the full spec, revision (`spec_hash`), group (`null` for unfiltered), toolchain, module builds, and each target's status, failure reason, type and axiom results with wrapper and command log references. Unselected entries are `not_checked`. Registration requires the run still to be active with the same revision and spec; otherwise only logs remain. Missing tools or an unreadable result cannot establish success.

The grouped `verify` result and `status RUN` JSON report `coverage`: `checked`, `failed`, `not_checked` and `total` for the full registered list and by group, plus target details. `status` reads the latest record for this revision without compiling. No usable receipt means no verified coverage. The denominator is **only the registered targets**, not all declarations, dependencies or claims in a paper.

Both `gate RUN verify` and `gate RUN release` retain their earlier requirements. For grouped specs they inspect the **last registered** runner receipt for this revision in insertion order, not the last success. They require one unfiltered `checked_local` result for the same spec, with every target exactly once and no extras. Check each build, import, declaration, type, axiom report, command, timeout and log against the list; counts alone cannot pass. Single-target and grouped receipts cannot substitute for one another.

Successful filtered runs are `partial`, never cumulative. A later `partial` or `failed` check displaces a full success. Withdrawing, losing or corrupting the latest receipt cannot revive an older pass. Rerun `verify RUN` without a filter; `evidence-show` locates the recorded details.

## Hooks, review and collaboration

Hooks restore small context summaries and save checkpoints; they never compile or call a model. They retain lightweight metadata rather than raw private commands, tool responses or cryptographic fingerprints. Review is an ordinary mathematical note, not a host-only signature ceremony. SQLite writes still go through the controller to avoid corrupting saved work.

Keep actual assumptions and unresolved objections visible. Distinguish independent review from sequential role passes. Preserve useful failure notes, respect the user's stop request, and avoid mandatory token quotas, repeated approvals and hash-validation detours. Host permissions and publication scope are unchanged.
