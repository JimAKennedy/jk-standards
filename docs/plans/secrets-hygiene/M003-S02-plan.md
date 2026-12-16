---
class: plan
---

# M003/S02 plan — The declared-secrets check

Status: current (2026-12-16)

**Slice:** M003/S02, in `docs/plans/secrets-hygiene/ledger.md`
**Rows:** R19
**Classification:** architectural; design in this plan and `M003-decisions.md` (2026-12-16)

## Task status

- [ ] Task 1 — the `secrets_declared` check module
- [ ] Task 2 — register the check: hook, docs, fixtures, standard section

## Definition of Done

Copied from the ledger:

- [ ] A `secrets-declared` check fails on any `secrets.X` in
      `.github/workflows/*.yml` that is not declared, exempting
      `GITHUB_TOKEN` and resolving `secrets: inherit` through local `./`
      callees
- [ ] In a repo with `.github/dependabot.yml`, a secret used by a workflow
      that runs on `pull_request` must also declare the Dependabot store
- [ ] A `# secrets-declared-ok: <reason>` marker suppresses exactly the
      flagged line
- [ ] The check is registered, exposed as a pre-commit hook, documented
      through the `checks/**` drift pairs, and green over this repo

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `emit-fresh` | `jk-standards emit all --check` |
| `discipline` | `jk-standards all` (plus `--base main`) |
| `gate` | `scripts/verify.sh` |

## Design

The check reads `cfg.secrets` (S01). When it is `None`, the check prints
one summary line, `secrets-declared: no secrets: section — skipped`, and
passes. Otherwise it scans `cfg.workflow_perm_dir`, the same workflow
directory and extensions the other workflow checks use, through
`jk_standards.workflows`.

1. **References.** Each line is scanned for `secrets.NAME` and
   `secrets['NAME']` / `secrets["NAME"]`. Lines whose stripped text starts
   with `#` are skipped. `GITHUB_TOKEN` is always exempt.
2. **Callee inputs.** A workflow whose only trigger is `workflow_call`, and
   which declares `on.workflow_call.secrets.NAME`, uses `secrets.NAME` as
   an input, not as a repo secret. That reference is not checked in the
   callee. The one exception is item 3.
3. **`inherit`.** A job with `uses: ./.github/workflows/C.yml` and
   `secrets: inherit` makes every reference in C a repo-secret use under
   the caller's triggers. A reference counts as a use when either:
   - it is one of C's inputs; or
   - it is a non-input reference C already exposes.

   That is resolved transitively through local callees, with a visited set
   to guard against cycles. The finding sits on C's reference line, with
   `(via inherit from <caller>:<line>)`.
4. **Explicit mapping.** With `secrets: {X: ${{ secrets.Y }}}`, Y is a
   reference in the caller file and is caught by item 1.
5. **Triggers.** A workflow's effective events are its own `on` events,
   other than `workflow_call`, plus the effective events of every local
   caller that calls it, transitively. The shorthand forms `on: push` and
   `on: [push, pull_request]` are handled.
6. **Undeclared.** A use whose name is not in `cfg.secrets` is reported as:
   `secrets-declared: <file>:<line>: secrets.<NAME> is not declared in jk-standards.yaml`.
7. **Dependabot store.** When `.github/dependabot.yml` (or `.yaml`)
   exists, a use whose effective events include `pull_request`,
   `pull_request_review` or `pull_request_review_comment`, and whose
   declaration lacks `dependabot`, is reported as
   `… is used on pull_request but not declared for the dependabot store`.
8. **Hatch.** A line carrying `# secrets-declared-ok: <non-empty reason>`
   suppresses findings on that line only. A bare
   `# secrets-declared-ok` with no reason does not suppress.

## Task 1 — the `secrets_declared` check module

**Files:** create `src/jk_standards/checks/secrets_declared.py` and
`tests/test_secrets_declared.py`.

Steps:

1. Write the failing tests first, each building a temporary repo with
   `jk-standards.yaml` and workflows:
   - absent section → skipped, 0, and the summary line printed;
   - `secrets: []` and a workflow using `secrets.FOO` → 1 finding at the
     right `file:line`;
   - a declared `FOO` → 0;
   - `secrets.GITHUB_TOKEN` → 0;
   - the bracket form `secrets['FOO']` is found;
   - a commented-out line is ignored;
   - a `workflow_call`-only callee with input `KEY` → 0;
   - the same callee also on `workflow_dispatch` → 1;
   - a local caller with `secrets: inherit` → 1 on the callee's line,
     naming the caller;
   - an explicit mapping `KEY: ${{ secrets.FOO }}` with `FOO` undeclared →
     1 on the caller's line;
   - an inherit cycle (A→B→A) terminates;
   - with `dependabot.yml`:
     - a `pull_request` workflow using `FOO` declared `[actions]` → 1
       (store);
     - declared `[actions, dependabot]` → 0;
     - the same declaration without `dependabot.yml` → 0;
     - `pull_request` reaching a callee through `inherit` → 1 on the
       callee;
     - a `push`-only workflow → 0;
   - the hatch with a reason → 0;
   - the hatch with no reason → still 1;
   - the hatch on the line above the reference → still 1;
   - the shorthand triggers `on: pull_request` and `on: [push, pull_request]`
     are read correctly.
2. Run the tests and see them fail.
3. Implement `run(root, cfg) -> int` following the design. It reuses
   `workflows.iter_workflow_files` and `workflows.load_workflow`, and
   prints through `output` like its neighbours. The module docstring
   states the rule, the mechanism, the two documented limits (`push` is
   not covered, and remote reusable workflows are not resolved) and the
   hatch.
4. Run the tests to green, then the validation set.

## Task 2 — register the check

**Files:** the same set `883eb21` and `4498842` touched for their checks:
- `src/jk_standards/checks/__init__.py` (`CHECKS`);
- `.pre-commit-hooks.yaml` (`hook-secrets-declared` region);
- `.pre-commit-config.local.yaml`, if it lists the repo's own hooks;
- `docs/checks.md` and `site/src/content/docs/reference/checks.mdx`;
- the `README.md` check tables;
- `ARCHITECTURE.md`, if its component or invariant tables list checks;
- `scripts/verify.sh`, if it enumerates checks;
- `CHANGELOG.md`;
- the re-emitted `checks.json` and `doc-coverage.json`;
- the "What the toolkit enforces" section of `docs/secrets-standard.md`.

Steps:

1. Register the check and run `jk-standards secrets-declared` over this
   repo. With `secrets: []` it must be green. The one candidate reference,
   `skill-evals.yml`'s `ANTHROPIC_API_KEY`, is a `workflow_call` input that
   no local caller inherits.
2. Write the docs entries (rule, mechanism, limits, hatch). Check the
   count-drift triggers: no numerals for the check count.
3. Run `jk-standards emit all`, then the full validation set, including
   `jk-standards all --base main`.
4. Tick the DoD boxes, set the slice to `done`, and append the evidence.
