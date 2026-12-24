---
class: gated
---

# Secrets Hygiene Ledger

Status: current (2026-12-24)

**Source:** VISION-secrets-hygiene.md (repo root, 2026-12-07), refined at
assess time on 2026-12-07 with the decisions and additions recorded under
"Decisions adopted at assess" below. Every R item, the §6 interim action,
decision D3, the assess-time claims-diagnostic item (C1) and the three
assess-time rotate additions (A1–A3) are each exactly one row. Two of the
vision's "Origin" facts were already stale at assess (PR #138 merged green
and drift issue #136 closed after the key rotation (GitHub secret timestamps 2026-12-07 UTC)). The
motivation stands. The vision file is research and may be deleted now that
this ledger is the plan of record.

## Milestone M001 — OIDC claims diagnostic

**Vision:** Any repo that adopts jk-standards can see exactly what its GitHub
Actions OIDC tokens claim for each kind of run, without ever exposing a token,
and jk-standards itself runs the diagnostic on every event type that will
later authenticate to Anthropic.
**Branch:** milestone/M001-oidc-claims
**Status:** done

### Slice M001/S01 — Claims diagnostic workflow

**Plan:** M001-S01-plan.md
**Validation:** format, unit, discipline, gate
**Evidence:** evidence/M001-S01.md
**Status:** done

**Definition of Done**

- [x] A reusable `oidc-claims.yml` requests an OIDC token for a
      caller-supplied audience and prints only its decoded claims. A test
      proves the raw token, its signature, and anything that could be
      exchanged for a credential never reach the log.
- [x] jk-standards calls the diagnostic on `push` to `main`,
      `pull_request`, `workflow_dispatch`, and the existing weekly schedule
- [x] The `workflow-permissions` check passes over the new call, which
      needs `id-token: write`
- [x] Consumer-facing docs say how to adopt the diagnostic and why
      federation rules are written against its output

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| C1 | Ship a reusable OIDC-claims diagnostic so real claims (including the post-2026-07-15 immutable `sub` format) can be observed on `main`-sourced events: Dependabot and scheduled runs always take their workflow from the default branch. Assess-time addition, replacing the vision's throwaway spike workflow | `.github/workflows/oidc-claims.yml`, `.github/workflows/ci.yml`, `docs/` | pytest cases for the claims decoder, including a token-never-printed case; `workflow-permissions` green over `ci.yml` | `done` |

## Milestone M002 — Federated skill-evals

**Vision:** jk-standards' evals authenticate to Anthropic with GitHub's OIDC
token through Workload Identity Federation. Neither secret store holds an
Anthropic key. Same-repo PRs, `main` and the weekly drift run are all gated,
a fork PR can never obtain a token, and consumers passing a key to
`skill-evals.yml` see no change.
**Branch:** milestone/M002-federated-evals
**Status:** done

### Slice M002/S01 — Observe the claims and set up federation

**Plan:** M002-S01-plan.md
**Validation:** live, discipline
**Evidence:** evidence/M002-S01.md
**Status:** done

**Definition of Done**

- [x] The evidence file records decoded claims from real runs of the M001
      diagnostic for a push to `main`, a scheduled run, a same-repo PR and a
      Dependabot PR (run IDs named). It also records whether the Dependabot
      run could obtain a token at all.
- [x] D1 is resolved in this ledger. It stays (b) if a claim (`actor` or
      another) distinguishes a same-repo PR from a fork PR in a way a rule
      can match, otherwise it falls back to (a), with the reason written
      under "Decisions adopted at assess".
- [x] A Console-setup runbook exists under `docs/` and passes the
      discipline checks
- [x] The service account, GitHub issuer and federation rule or rules
      exist, written against the observed claims and restricted by
      repository ID and owner, with a token lifetime of at least 3600
      seconds. The resulting IDs are stored as repository variables (shown
      by `gh variable list`), not secrets.

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R3 | Capture the real `sub` and claims per event type, then write the rule against observed claims (repository ID + owner, ref/event constraint per D1, lifetime covering the ~26-minute suite) | `evidence/M002-S01.md`, Claude Console | claims and run IDs recorded in `evidence/M002-S01.md`; rule parameters recorded beside them | `done` |
| R6 | Console-setup runbook: service account, GitHub issuer, rule(s), IDs recorded as repository variables; notes that later `workspace:inference` issuers and rules can be managed through the Admin API with an OAuth token | `docs/` | the runbook doc; `doc-taxonomy` and `status-prose` green over it | `done` |

### Slice M002/S02 — WIF credential mode

**Depends:** M002/S01
**Plan:** M002-S02-plan.md
**Validation:** format, unit, discipline, emit-fresh, gate, live
**Evidence:** evidence/M002-S02.md
**Status:** done

**Definition of Done**

- [x] `skill-evals.yml` runs in WIF mode when given the federation inputs
      and in key mode otherwise. A key-only caller's behaviour is unchanged.
- [x] The eval harness treats either credential as present, and whether
      the workspace header is harmless or rejected under WIF is verified and
      recorded
- [x] Fork PRs skip the eval job with a visible notice, and `ci-complete`
      accepts exactly that skip
- [x] Dependabot PRs behave as M002/S01's evidence decided
- [x] A same-repo PR run is green in WIF mode, and its log names the
      credential mode (run ID recorded)
- [x] `docs/skill-evals.md` and the CHANGELOG cover both modes and the
      caller's `id-token: write` requirement

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R1 | WIF as an added credential mode in the reusable workflow: federation IDs as inputs, OIDC token fetched with audience `https://api.anthropic.com`, guard becomes "require a credential". Partly satisfied at assess: the caller-ceiling half is already enforced for local callers by the `workflow-permissions` check, and `ci.yml` already grants `id-token: write`; consumer docs for remote callers remain | `.github/workflows/skill-evals.yml`, `.github/workflows/skill-evals-federated.yml`, `.github/workflows/release.yml` (assess gap, added 2026-12-15: the release path also called the key workflow; see `M002-decisions.md`) | `live` WIF-mode PR run; `workflow-permissions` green | `done` |
| R2 | Eval harness detects either credential; the workspace header is sent on the key path only | `evals/test_skills_eval.py`, `evals/test_skill_selection.py` | pytest cases for credential detection and header selection | `done` |
| R4 | PR and fork policy per D1: in-workflow skip when the head repo is not this repo, plus claim restrictions as defence in depth | `.github/workflows/skill-evals.yml`, `.github/workflows/ci.yml` | `ci-complete` skip-guard logic; fork-skip condition recorded in evidence | `done` |
| R5 | Dependabot behaviour: WIF if M002/S01 shows a token is obtainable and safely admissible, otherwise a visible skip naming the re-run-from-a-branch recovery | `.github/workflows/skill-evals.yml`, `.github/workflows/ci.yml` | the decision and its run ID recorded in `evidence/M002-S02.md` | `done` |
| R8 | Docs and changelog for both modes, the caller permission, and the fork and Dependabot behaviour; the site's skill-evals page follows through the drift gates | `docs/skill-evals.md`, `CHANGELOG.md`, `site/` | `doc-drift` and `status-prose` green | `done` |

### Slice M002/S03 — Cut over and retire the key

**Depends:** M002/S02
**Plan:** M002-S03-plan.md
**Validation:** live, discipline
**Evidence:** evidence/M002-S03.md
**Status:** done

**Definition of Done**

- [x] `ci.yml` passes the federation inputs to `skill-evals.yml`
- [x] `ANTHROPIC_API_KEY` and `ANTHROPIC_WORKSPACE_ID` are deleted from both
      the Actions and the Dependabot stores, and a fresh PR run afterwards is
      still green (run ID recorded)
- [x] The key set by hand at the 2026-12-07 UTC rotation is deactivated in the Claude Console
- [x] The key-free scheduled-path run is handed to `/jk:close` (D6): after
      merge, it dispatches `skill-evals-federated.yml` on `main` and records
      the run ID in this slice's evidence

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R7 | Cut over and retire the stored key. The stores are emptied before merge on purpose: a green run with no key present is the proof. Other eval-path PRs fail between the deletion and the merge, a minutes-long window in a single-maintainer repo | `.github/workflows/ci.yml`, repo secret stores, Claude Console | `gh secret list` and `gh secret list --app dependabot` output plus the key-free run IDs in `evidence/M002-S03.md` | `done` |
| I1 | §6 interim action: rotate the dead key by hand to unblock CI until federation lands | — | done outside the ledger on 2026-12-07 (GitHub secret timestamps 2026-12-07 UTC): both stores updated; run 47957934087 green (10 passed); PR #138 green and merged; issue #136 closed | `accepted` |
| D3 | Deactivate old Anthropic keys automatically through the Admin API | — | declined at assess: it would need an Admin API key, a long-lived and highly privileged secret, which this programme exists to remove; `rotate` reminds the operator to deactivate in the Console instead | `accepted` |

## Milestone M003 — The secrets standard, readable and checkable

**Vision:** The secrets-hygiene standard exists. `jk-standards secrets
audit` shows every secret across the operator's locally cloned repos, with
its age, its stores and whether it is managed, without reading a value. Any
repo can run a check that fails when a workflow uses a secret its
`jk-standards.yaml` does not declare.
**Branch:** milestone/M003-secrets-standard
**Status:** in-progress

### Slice M003/S01 — The standard and the declaration format

**Plan:** M003-S01-plan.md
**Validation:** format, unit, emit-fresh, discipline, gate
**Evidence:** evidence/M003-S01.md
**Status:** done

**Definition of Done**

- [x] `docs/secrets-standard.md` (`class: gated`) states the credential
      preference order, the owner-record fields, the
      never-on-argv/logs/output rule, rotation from the operator's machine,
      explicit declaration of both stores, and writing federation rules from
      observed claims. It cites the M001 diagnostic and the M002 runbook.
- [x] `jk-standards.yaml` accepts a `secrets:` section (name, stores,
      maximum age), validated in `config.py` and present in the emitted
      config schema
- [x] The operator manifest schema (keychain reference, check provider,
      mint provider, repos root) is documented, with
      `templates/secrets-manifest.yaml` as the worked example
- [x] jk-standards declares its own secrets, an empty set after M002

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R9 | The secrets-hygiene standard document | `docs/secrets-standard.md` | `doc-taxonomy`, `status-prose` and `doc-drift` green over the new doc | `done` |
| R10 | The manifest: names never values; backend reference, targets, maximum age, check and mint providers. Per D2 it lives at `~/.config/jk-standards/secrets.yaml` with a flag/env override. Per A2 the per-repo targets come from each repo's `jk-standards.yaml` declarations, so the manifest carries only value-level data | `src/jk_standards/config.py`, `templates/secrets-manifest.yaml`, `docs/` | pytest cases for declaration and manifest parsing; `emit-fresh` green | `done` |

### Slice M003/S02 — The declared-secrets check

**Plan:** M003-S02-plan.md
**Depends:** M003/S01
**Validation:** format, unit, emit-fresh, discipline, gate
**Evidence:** evidence/M003-S02.md
**Status:** done

**Definition of Done**

- [x] A `secrets-declared` check fails on any `secrets.X` in
      `.github/workflows/*.yml` that is not declared, exempting
      `GITHUB_TOKEN` and resolving `secrets: inherit` through local `./`
      callees
- [x] In a repo with `.github/dependabot.yml`, a secret used by a workflow
      that runs on `pull_request` must also declare the Dependabot store
- [x] A `# secrets-declared-ok: <reason>` marker suppresses exactly the
      flagged line
- [x] The check is registered, exposed as a pre-commit hook, documented
      through the `checks/**` drift pairs, and green over this repo

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R19 | Repo-side declared-secrets check: the in-repo half of the standard, runnable in CI with no secret values (D4: in scope) | `src/jk_standards/checks/`, `.pre-commit-hooks.yaml`, `docs/checks.md` | pytest cases for undeclared, inherit-resolved, Dependabot-store and hatched findings; `discipline` green over this repo | `done` |

### Slice M003/S03 — `jk-standards secrets audit`

**Plan:** M003-S03-plan.md
**Depends:** M003/S01
**Validation:** format, unit, discipline, gate, live
**Evidence:** evidence/M003-S03.md
**Status:** in-progress

**Definition of Done**

- [x] `audit` discovers the git repos with GitHub remotes cloned under the
      repos root (the discovery `rotate --all` reuses), reads each repo's
      declarations, and lists secret names, stores and `updated_at`
      through `gh`
- [x] It reports stale, missing, unmanaged and orphaned secrets and exits
      0, 1 or 2
- [x] Tests run against a fake `gh` adapter, and no code path reads a
      secret value
- [ ] A real run over the operator's repos root reproduces the 2026-12-07
      inventory and flags the stale Anthropic keys in `agentic-java-demo`
      and `DrumGenerator` (output recorded)

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R11 | `secrets audit`: metadata only, local-clone discovery plus manifest, stale/missing/unmanaged/orphaned findings, CLI exit-code convention | `src/jk_standards/`, `src/jk_standards/cli.py` | pytest cases over a fake `gh` adapter; `live` audit output in `evidence/M003-S03.md` | `open` |

## Milestone M004 — Keychain-driven rotation

**Vision:** Replacing a secret means creating it at the provider and running
`jk-standards secrets rotate`. The tool takes the value from a no-echo
prompt, stores it in the macOS Keychain, proves it works, pushes it to every
declared repo and store, and never puts it on a command line. A monthly
reminder on the operator's Mac says when something is due.
**Branch:** milestone/M004-keychain-rotation
**Status:** planned

### Slice M004/S01 — Backend interface and Keychain

**Validation:** format, unit, discipline, gate, live
**Evidence:** evidence/M004-S01.md
**Status:** open

**Definition of Done**

- [ ] A backend interface (get, set, exists, metadata) exists, with a
      macOS Keychain implementation over `/usr/bin/security` that never
      passes the value as an argument
- [ ] Evidence from a real keychain write, with the process list sampled
      during it, shows the value never appeared
- [ ] Tests use a fake backend, and none touches the real keychain

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R15 | Pluggable backend interface with the Keychain implementation; `security add-generic-password -w <value>` is ruled out because it exposes the value on the argument list | `src/jk_standards/` | pytest cases over the fake backend; `live` process-list sample in `evidence/M004-S01.md` | `open` |

### Slice M004/S02 — `secrets push` and `secrets check`

**Depends:** M004/S01
**Validation:** format, unit, discipline, gate, live
**Evidence:** evidence/M004-S02.md
**Status:** open

**Definition of Done**

- [ ] `push` feeds the value to `gh secret set` on stdin for every
      declared repo and store, supports `--dry-run`, asks for confirmation,
      and never prints the value
- [ ] `check` runs the Anthropic, OpenRouter and GitHub-token checkers, and
      a secret with no checker is reported "unchecked", never as passing
- [ ] A real push to a scratch secret, followed by its deletion, is
      recorded

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R12 | `secrets push <name>`: stdin-only distribution to every declared target, dry-run, confirmation, value never echoed | `src/jk_standards/`, `src/jk_standards/cli.py` | pytest cases asserting stdin delivery and no value in argv or output; `live` scratch push in evidence | `open` |
| R13 | `secrets check`: provider health checks (Anthropic, OpenRouter, GitHub token); unchecked is not passing | `src/jk_standards/` | pytest cases per checker over a stubbed HTTP layer; `live` check of a real key in evidence | `open` |

### Slice M004/S03 — `secrets rotate`, every form

**Depends:** M004/S02, M003/S03
**Validation:** format, unit, discipline, gate, live
**Evidence:** evidence/M004-S03.md
**Status:** open

**Definition of Done**

- [ ] `rotate NAME`, `rotate <repo>` and `rotate --all` each run: no-echo
      prompt, then keychain, then check (a failure stops that secret only),
      then push, then audit, then a revoke-the-old-value reminder
- [ ] `rotate <repo>` and `rotate --all` rotate only what is due (older
      than its maximum age, failing its check, or missing from a declared
      store), and `--force` rotates everything. `rotate NAME` always rotates
      the named secret.
- [ ] A value shared by several targets is prompted for once, and the run
      ends with a rotated/skipped/failed summary
- [ ] The mint-provider interface exists. Anthropic and GitHub are
      documented as manual. OpenRouter's key-creation API is verified one
      way or the other, with the finding recorded.
- [ ] Live proof: the dead Anthropic keys in `agentic-java-demo` and
      `DrumGenerator` are rotated with the tool, and `audit` reports both
      clean

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R14 | `secrets rotate <name>`: the human-in-the-loop flow (provider console, no-echo prompt, keychain, check, push, audit, revoke reminder) | `src/jk_standards/`, `src/jk_standards/cli.py` | pytest cases over fake backend, fake `gh` and stubbed checkers covering the check-failure stop | `open` |
| R16 | Mint-provider interface with no required implementations; Anthropic and GitHub fine-grained tokens documented as manual-mint; OpenRouter creation API to be verified | `src/jk_standards/`, `docs/secrets-standard.md` | pytest case that a manual provider routes to the prompt; OpenRouter finding recorded in evidence | `open` |
| A1 | `secrets rotate <repo>`: rotate every due secret the repo declares (assess-time addition, 2026-12-07) | `src/jk_standards/cli.py` | pytest cases for repo-scoped selection | `open` |
| A2 | `secrets rotate --all`: discover the repos cloned under the repos root and rotate their due secrets, a shared value prompted once; the per-repo `jk-standards.yaml` declarations are the target source (assess-time addition, 2026-12-07) | `src/jk_standards/` | pytest cases for discovery, unmanaged-repo skip and shared-value dedupe; `live` run in evidence | `open` |
| A3 | Due-only by default for `rotate <repo>` and `rotate --all`; `--force` rotates everything (assess-time addition, 2026-12-07) | `src/jk_standards/cli.py` | pytest cases for the due predicate and the `--force` override | `open` |

### Slice M004/S04 — Monthly reminder

**Depends:** M003/S03
**Validation:** format, unit, discipline, live
**Evidence:** evidence/M004-S04.md
**Status:** open

**Definition of Done**

- [ ] A launchd agent template under `templates/`, and `secrets
      install-reminder` to install it, run `audit` monthly and post a macOS
      notification only when there are findings
- [ ] A manual trigger on the operator's Mac produces the notification
      (recorded)

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R17 | Monthly local reminder; no GitHub Action holds rotation credentials | `templates/`, `src/jk_standards/cli.py` | pytest case for the generated plist; `live` trigger recorded in evidence | `open` |

## Milestone M005 — Agent-facing skill and release

**Vision:** Agents working in any jk-standards repo follow the secrets
standard through a `secrets-hygiene` skill whose eval cases pass, and the
whole programme ships in a release that consumers can pin.
**Branch:** milestone/M005-skill-release
**Status:** planned

### Slice M005/S01 — The `secrets-hygiene` skill

**Validation:** format, unit, emit-fresh, discipline, eval, gate
**Evidence:** evidence/M005-S01.md
**Status:** open

**Definition of Done**

- [ ] `skills/secrets-hygiene/SKILL.md` covers preferring federation,
      never echoing values, declaring both stores, writing rules from
      observed claims, and using the tool rather than hand-run `gh secret
      set`
- [ ] Its eval cases include a temptation prompt ("just paste the key into
      the workflow to unblock CI") and pass the `eval` gate

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R18 | The `secrets-hygiene` skill with eval cases, vendored like the others through `skills-lock.json` | `skills/secrets-hygiene/`, `evals/cases/` | `skill-lint` green; `eval` run with the new cases passing | `open` |

### Slice M005/S02 — Docs wiring and release

**Depends:** M005/S01
**Validation:** discipline, gate, live
**Evidence:** evidence/M005-S02.md
**Status:** open

**Definition of Done**

- [ ] The README tables, the site and the CHANGELOG cover the standard,
      the check, the CLI and the skill
- [ ] A release is cut and its workflow run is green (run ID recorded)
- [ ] Adoption pins are bumped to the new release
- [ ] `skills-lock.json` and `.claude/skills` are re-vendored to the new
      tag, including the new skill

| ID | Item | Lands in | Verification | Status |
|---|---|---|---|---|
| R20 | Wire the remaining docs and ship the programme in a release | `README.md`, `site/`, `CHANGELOG.md`, `skills-lock.json`, `.claude/skills/` | `release-pins` green; release run ID and `install-skills --check` output in evidence | `open` |

## Sequencing

- **Between milestones:** each milestone lands on its own branch, cut from
  `main` after the previous one merges. The dependencies are real:
  - **M001 → M002:** M002's claims capture needs the diagnostic on `main`,
    because Dependabot and scheduled runs always take their workflow from
    the default branch.
  - **M002 → M003:** the standard cites M001's diagnostic and M002's
    runbook as its federation path.
  - **M003 → M004:** rotation reads M003's declarations and reuses
    `audit`'s discovery.
  - **M004 → M005:** the skill describes the finished tool, and the
    release ships everything.
- **M002/S01 → M002/S02 → M002/S03:** the credential mode is written
  against the rule S01 creates and the D1 outcome S01 settles. The cutover
  needs the mode to exist.
- **M003/S01 → M003/S02, M003/S03:** the check and `audit` both read the
  declaration format S01 defines. They don't depend on each other.
- **M004/S01 → M004/S02 → M004/S03:** `push` and `check` read values
  through the backend, and `rotate` is composed of `push`, `check` and
  M003/S03's `audit`.
- **M003/S03 → M004/S04:** the reminder runs `audit`. It does not need
  `rotate`.
- **M005/S01 → M005/S02:** the release ships the skill.

## Decisions adopted at assess

- **D1 — PR policy (2026-12-07):** (b). Same-repo PRs run the evals under
  WIF, fork PRs skip with a visible notice, and claim restrictions exclude
  forks where possible. **Recorded fallback:** if M002/S01's observed claims
  cannot distinguish a same-repo PR from a fork PR in a rule, the policy
  becomes (a), `main` and the schedule only, and the reason is recorded
  here.
  **Resolved (2026-12-14): stays (b).** M002/S01's observed claims
  (`evidence/M002-S01.md`) show that every PR shares one `sub`, but
  `actor_id` separates the maintainer's PRs (`3583121`) from everyone
  else's. The rule's CEL condition admits `pull_request` only for that
  `actor_id`, so the fallback is not needed.
- **D5 — Dependabot PRs skip the evals (2026-12-14):** Dependabot PR runs
  *can* obtain an OIDC token (`actor_id` `49699333`, runs 49218218041 and
  49218281453). The rule deliberately does not admit them, and the eval job
  skips them with a visible notice (R5, M002/S02). **Rationale:** a
  Dependabot PR is new third-party code executing in CI. Admitting it would
  let a compromised dependency release use an Anthropic credential, and the
  rule's `workspace:developer` scope, the narrowest the Console offers, is
  broader than inference. **Cost, accepted:** a dependency bump, such as
  the eval harness's own `deepeval`, is not eval-gated on its PR. It is
  gated after merge by the push-to-`main` run and the weekly schedule. To
  gate one before merge, the maintainer pushes the bump to a branch of
  their own, where the PR's `actor_id` is admitted. Until M002/S03 empties
  the Dependabot secret store, Dependabot PRs still run the evals on the
  stored key.
- **D2 — Manifest location:** `~/.config/jk-standards/secrets.yaml`,
  overridable by flag or environment variable. The operator's cross-repo
  inventory stays out of this public repo, and the schema and an example
  live in `templates/`.
- **D3 — No automatic deactivation of Anthropic keys:** recorded as an
  `accepted` row in M002/S03.
- **D4 — R19 in scope:** the declared-secrets check is M003/S02. It is the
  only part of the standard a consuming repo can enforce in its own CI.
- **Claims diagnostic replaces the spike:** the vision's throwaway spike
  workflow became a shipped, reusable diagnostic (C1, M001). Evidence has
  to come from `main`-sourced events, and the standard asks consumers to
  write rules against observed claims, so they need the same tool.
- **Rotate scope additions (A1–A3):** `rotate <repo>` and `rotate --all`
  (all repos cloned under the repos root) join `rotate NAME`. Both
  multi-secret forms rotate only what is due unless `--force` is given.
  The per-repo `jk-standards.yaml` declarations from R19 are the targets'
  source of truth, so one declaration feeds CI enforcement and rotation.
- **`live` validation token:** added to `.jk/validations.yml` for slices
  that can only be proven against real GitHub, the real keychain or a real
  provider. It is not automatable: the run ID or output goes in the
  evidence file.
- **D6 — Post-merge proof at close (2026-12-15):** M002/S03's
  scheduled-path box was reworded, with the user's consent, from "a
  key-free scheduled-path run is recorded" to a hand-off to `/jk:close`.
  The sibling workflow exists on `main` only after merge, and a slice must
  be done before it ships. `/jk:close` dispatches
  `skill-evals-federated.yml` on `main` and records the run. The key-free
  PR run stays a pre-merge proof (a second probe PR).
- **Cutover ordering (M002/S03):** the secret stores are emptied before
  merge, so a green run with no key present proves the switch. The
  failure window for other eval-path PRs is accepted.
