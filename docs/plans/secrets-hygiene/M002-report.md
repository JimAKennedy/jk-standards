---
class: plan
---

# M002 report — Federated skill-evals

Status: current (2026-12-15)

Review record for milestone M002 of `docs/plans/secrets-hygiene/ledger.md`,
generated at the `/jk:auto` review gate. The next step is a human reading
this and choosing `/jk:ship`.

**Vision:** jk-standards' evals authenticate to Anthropic with GitHub's OIDC token through Workload Identity Federation. Neither secret store holds an Anthropic key. Same-repo PRs, `main` and the weekly drift run are all gated, a fork PR can never obtain a token, and consumers passing a key to `skill-evals.yml` see no change.

**Branch:** `milestone/M002-federated-evals` (19 commits on top of `main`,
rebased onto `main` on 2026-12-15 before the probes; not yet pushed under
its own name).

## Slices

| Slice | Title | Rows | Status |
|---|---|---|---|
| M002/S01 | Observe the claims and set up federation | R3, R6 done | done |
| M002/S02 | WIF credential mode | R1, R2, R4, R5, R8 done | done |
| M002/S03 | Cut over and retire the key | R7 done; I1, D3 accepted | done |

## Definition of done

Every box is checked in the ledger. One box was reworded mid-run with the
user's consent (D6, M002/S03, last box). The original wording and the
reason are recorded below and in the ledger.

- [x] (M002/S01) The evidence file records decoded claims from real runs of the M001 diagnostic for a push to `main`, a scheduled run, a same-repo PR and a Dependabot PR (run IDs named). It also records whether the Dependabot run could obtain a token at all.
- [x] (M002/S01) D1 is resolved in this ledger. It stays (b) if a claim (`actor` or another) distinguishes a same-repo PR from a fork PR in a way a rule can match, otherwise it falls back to (a), with the reason written under "Decisions adopted at assess".
- [x] (M002/S01) A Console-setup runbook exists under `docs/` and passes the discipline checks
- [x] (M002/S01) The service account, GitHub issuer and federation rule or rules exist, written against the observed claims and restricted by repository ID and owner, with a token lifetime of at least 3600 seconds. The resulting IDs are stored as repository variables (shown by `gh variable list`), not secrets.
- [x] (M002/S02) `skill-evals.yml` runs in WIF mode when given the federation inputs and in key mode otherwise. A key-only caller's behaviour is unchanged.
- [x] (M002/S02) The eval harness treats either credential as present, and whether the workspace header is harmless or rejected under WIF is verified and recorded
- [x] (M002/S02) Fork PRs skip the eval job with a visible notice, and `ci-complete` accepts exactly that skip
- [x] (M002/S02) Dependabot PRs behave as M002/S01's evidence decided
- [x] (M002/S02) A same-repo PR run is green in WIF mode, and its log names the credential mode (run ID recorded)
- [x] (M002/S02) `docs/skill-evals.md` and the CHANGELOG cover both modes and the caller's `id-token: write` requirement
- [x] (M002/S03) `ci.yml` passes the federation inputs to `skill-evals.yml`
- [x] (M002/S03) `ANTHROPIC_API_KEY` and `ANTHROPIC_WORKSPACE_ID` are deleted from both the Actions and the Dependabot stores, and a fresh PR run afterwards is still green (run ID recorded)
- [x] (M002/S03) The key set by hand at the 2026-12-07 UTC rotation is deactivated in the Claude Console
- [x] (M002/S03) The key-free scheduled-path run is handed to `/jk:close` (D6): after merge, it dispatches `skill-evals-federated.yml` on `main` and records the run ID in this slice's evidence

## Validation

| Slice | Token | Result |
|---|---|---|
| M002/S01 | live | claims from runs 47974290058 (push), 47973981509 (PR), 49229697125 (schedule), 49218218041 / 49218281453 (Dependabot); `gh variable list` recorded |
| M002/S01 | discipline | `jk-standards all` exit 0 |
| M002/S02 | format, unit, discipline, emit-fresh, gate | exit 0; pytest 610 passed, 1 skipped; verify.sh 19 passed, 0 failed |
| M002/S02 | live | probe PR #147: run 49539846600 eval green in WIF but offline matrix red (fixed); run 49545907321 all green, eval `credential mode: wif`, 10 passed |
| M002/S03 | live | stores emptied (`gh secret list` before/after); probe PR #148 run 49599625586 all green with no secret stored; old key removed (user) |
| M002/S03 | discipline | `jk-standards all` exit 0 |

Re-run at the gate on head `01afa39`:
- format exit 0;
- pytest 610 passed, 1 skipped;
- `jk-standards all` exit 0 and `emit all --check` exit 0;
- `jk-standards all --base origin/main`: doc-drift, 2 mappings triggered,
  all satisfied; status-prose, no violations;
- `scripts/verify.sh`: 19 passed, 0 failed, 4 skipped (CI-only).

## Traceability

Every branch commit carries a `Slice:` line. None is untraced:

- `0f6d973` plan: M002/S01 plan and decisions (secrets-hygiene) — Slice: M002/S01
- `50523bf` docs: WIF Console-setup runbook (M002/S01) — Slice: M002/S01, Rows: R6
- `03c4e8e` docs: runbook matches the Console as found; record the setup (M002/S01) — Slice: M002/S01, Rows: R6
- `7752441` docs: observed OIDC claims for push, PR, schedule and Dependabot (M002/S01) — Slice: M002/S01
- `45a8fdd` docs: D1 stays (b); Dependabot PRs skip the evals (D5) (M002/S01) — Slice: M002/S01
- `fc1b77d` docs: Console setup recorded; M002/S01 done — Slice: M002/S01, Rows: R3, R6
- `840a687` plan: M002/S02 plan and decisions (secrets-hygiene) — Slice: M002/S02
- `c9c4198` feat: eval harness accepts a key or WIF credential (M002/S02) — Slice: M002/S02, Rows: R2
- `3da8434` feat: skill-evals-federated.yml, the keyless sibling (M002/S02) — Slice: M002/S02, Rows: R1
- `a2f24ed` feat: CI and release evals run keyless; forks and Dependabot skip visibly (M002/S02) — Slice: M002/S02, Rows: R4, R5, R1
- `38fbcd1` docs: both eval credential modes, the skips and the changelog (M002/S02) — Slice: M002/S02, Rows: R8
- `bb613bf` docs: Task 4 validation results (M002/S02) — Slice: M002/S02
- `47dd48b` docs: record the pre-probe rebase onto main (M002/S02) — Slice: M002/S02
- `0884cdb` fix: raise the no-credential error before importing the SDK (M002/S02) — Slice: M002/S02, Rows: R2
- `709a7dc` docs: live WIF run green; M002/S02 done — Slice: M002/S02, Rows: R1, R2, R4, R5, R8
- `78de69d` plan: M002/S03 plan and decisions; D6 hands the post-merge proof to close — Slice: M002/S03
- `974062d` docs: both secret stores emptied of the Anthropic key (M002/S03) — Slice: M002/S03, Rows: R7
- `538c191` docs: the old key deactivated, with every Console key removed (M002/S03) — Slice: M002/S03, Rows: R7
- `01afa39` docs: key-free PR run green; M002/S03 done — Slice: M002/S03, Rows: R7

## Things a reviewer should look at twice

- **The slice was widened once (the release path).** `release.yml` evaluated
  skills with the stored key on tag pushes, and the S01 rule did not admit
  tags. Neither assess nor planning anticipated this. `release.yml` joined
  R1, and the user added a release-tag clause to the rule, confirmed on
  2026-12-15 (full condition in `evidence/M002-S02.md`). It is not yet
  exercised: the next `v*.*.*` tag push is its first live use.
- **D6 changed a DoD box mid-run.** The key-free scheduled-path run cannot
  exist before merge. `/jk:close` now dispatches `skill-evals-federated.yml`
  on `main` and records it. Read it as a promise the close must keep.
- **The cutover window is open now.** Both secret stores are empty, so any
  other PR touching eval paths fails its eval job until this merges.
  Dependabot PRs are not affected: they skip by D5.
- **Every Anthropic API key in the organization was removed** (the user,
  2026-12-15). That goes beyond this slice's single key, so anything else
  that used one (other repos, local `make eval`) has no credential now.
- **The eval workflows are a sibling pair, not one workflow.** The steps
  are duplicated, kept identical by `tests/test_skill_evals_workflows.py`.
  `skill-evals.yml` lost its own schedule; consumers never saw it.
- **A bug caught only by the live probe.** `client_from_env` imported the
  SDK before checking for a credential, which broke CI's `[dev]`-only
  matrix. The local gate could not see it, because the local venv has the
  `[eval]` extra. It is fixed, and reproduced locally by hiding
  `anthropic`. A gate step that runs the unit suite without the extra
  would catch the class.
- **`workspace:developer` scope.** The Console offered nothing narrower;
  narrowing to `workspace:inference` would go through the Admin API.
- **Fork and Dependabot skips are proven by tests, not yet seen live.**
  The first Dependabot PR after merge should show the D5 notice.
- **Rebased before the probes.** The only conflict was the `[eval]` extra
  in `pyproject.toml` (`deepeval==4.3.7` from `main`, `anthropic>=1.6`
  from here); both lines were kept.

## Decisions (verbatim from M002-decisions.md)

# M002 decisions

Status: current (2026-12-15)

Append-only record of every question, answer, and choice made on the user's
behalf while planning and executing M002 (secrets-hygiene: federated
skill-evals), per `/jk:auto`.

## 2026-12-07 — planning M002/S01

- **Q:** M002/S01 needs a Dependabot PR's OIDC claims. How should we get
  them? — **A:** wait for Monday. Dependabot's weekly run and the
  `oidc-claims.yml` schedule (`17 6 * * 1`) both fall on Monday 2026-12-14
  (UTC).
- **Q:** proposed federation rule shape: one rule bound to the evals'
  single workspace, with static `claims` pinning `repository_id`
  `1312343820` and `repository_owner_id` `3583121`, and a CEL `condition`
  admitting `sub == "repo:JimAKennedy@3583121/jk-standards@1312343820:ref:refs/heads/main"`
  or (`event_name == "pull_request"` and `actor_id == "3583121"`). Dependabot
  is added only if the S01 evidence admits it. — **A:** approved (one rule,
  CEL condition).
- **Q:** which workspace should the rule and service account be bound to?
  — **A:** the current evals workspace, the one whose ID is in the
  `ANTHROPIC_WORKSPACE_ID` secret today. Binding to a single workspace
  means WIF mode needs no workspace ID.
- **Decision:** S01 is classified **bounded** (an operational runbook plus
  recorded evidence; no code). — **Why:** the rule's design was approved
  above, and nothing in the slice changes code or workflow behaviour.
- **Decision:** the claims already observed are recorded as M002/S01
  inputs: a push to `main` (run 47974290058) and a same-repo PR (run
  47973981509, PR #141). — **Why:** they are the real runs the evidence
  file must name. Both show the immutable `sub` format
  (`repo:JimAKennedy@3583121/jk-standards@1312343820:…`) and not the
  `repo:<owner>/<repo>:…` form in Anthropic's GitHub Actions guide.
- **Decision:** the OAuth scope is `workspace:inference` and
  `token_lifetime_seconds` is 3600. — **Why:** the evals only call the
  Messages API, so this is the narrowest scope that covers them. 3600 is
  the Anthropic default and covers the ~26-minute suite.
- **Deferred (at the Task 1 → Task 2 boundary, planned pause):** the
  scheduled and Dependabot claims arrive on Monday 2026-12-14 (UTC), and
  the Console setup is the user's to perform from the runbook. `/jk:auto`
  stops after Task 1 and resumes from the files once both exist.
- **Deferred to M002/S02 planning:** the jti single-use rule. Anthropic
  accepts each GitHub token only once, and a GitHub token lives about 5
  minutes. If the eval harness builds more than one client, or the SDK
  re-exchanges mid-suite, it needs a fresh JWT for each exchange, not one
  static token file. S02's design must settle this (a token provider that
  calls the request URL, or one client per run).

## 2026-12-07 — executing M002/S01, Task 1

- **Judgment call:** the runbook lives at `docs/wif-setup.md` and is mapped
  only from `oidc-claims.yml` for now. — **Why:** that workflow is the only
  current source the runbook describes. `skill-evals.yml` does not read the
  variables until S02, which adds it as a mapped source.
- **Judgment call:** the service account gets the `developer` organization
  role. — **Why:** the only other role Anthropic documents is `admin`, and
  the rule's `workspace:inference` scope is the effective ceiling anyway.
- **Judgment call:** the runbook names three repository variables:
  `ANTHROPIC_FEDERATION_RULE_ID`, `ANTHROPIC_ORGANIZATION_ID` and
  `ANTHROPIC_SERVICE_ACCOUNT_ID`, which are the SDK's own environment
  variable names. — **Why:** S02 can then map `vars.X` to `env.X` one to
  one. Whether Dependabot-triggered runs can read repository variables is
  checked against S01's Dependabot evidence, not assumed.

## 2026-12-07 — Console setup performed by the user (input to Task 4)

Recorded now so it survives until Task 4 runs on the post-Monday re-run.
These are identifiers, not credentials.

- **Repository variables** (`gh variable list`, set 2026-12-08 UTC):
  `ANTHROPIC_FEDERATION_RULE_ID` = `fdrl_01WJieSj5S49QzVSFdKeqGWD`,
  `ANTHROPIC_ORGANIZATION_ID` = `1f8d9480-671d-4b99-a8d7-6e69c33151bd`,
  `ANTHROPIC_SERVICE_ACCOUNT_ID` = `svac_016vF2C475thGP2rawuRcktv`.
- **Rule as created, confirmed by the user:**
  - no subject prefix;
  - static claims `repository_id` `1312343820` and `repository_owner_id`
    `3583121`;
  - the approved CEL condition, verbatim;
  - bound to the Default workspace only, which the user confirms is the
    evals workspace;
  - token lifetime 3600;
  - target: the developer-role service account;
  - the existing GitHub issuer, with a 1-hour maximum.
- **Deviation, accepted:** the scope is `workspace:developer`, not the
  planned `workspace:inference`. — **Why:** the Console wizard offered only
  developer or admin, and developer is the narrower one.
  `workspace:inference` is reachable only through the Admin API with an
  OAuth token. Narrowing to it is a possible later tightening, outside this
  slice. The runbook is corrected to match.
- **Correction made during setup:** the wizard pre-filled a static claim,
  `event_name` = `push`. Because every matcher must match, it would have
  confined the rule to push runs and blocked PRs, the schedule and
  dispatch. The user removed it on 2026-12-07. The runbook now warns about
  the pre-fill.

## 2026-12-14 — executing M002/S01, Task 3

- **Q:** Dependabot PR runs can obtain an OIDC token (`actor_id`
  `49699333`). Should the rule admit them so their PRs run the evals, or
  should they skip with a visible notice (R5)? — **A:** skip with a
  visible notice, as recommended, and record the rationale.
- **Decision:** D1 stays (b). It is resolved in the ledger, and D5
  (Dependabot skips) is added there with its rationale and accepted cost.
  — **Why:** `actor_id` is a claim the rule can match that separates the
  maintainer's PRs from all others. Dependabot's PR is third-party code
  that should not hold a credential before a human merges it.
- **Consequence for S02:** the eval job's skip condition must cover
  Dependabot (`github.actor == 'dependabot[bot]'`) as well as forks, each
  with its own notice. `ci-complete` must accept exactly those skips.
- **Judgment call:** the runbook explains the Dependabot exclusion beside
  the rule. — **Why:** an operator adapting the rule needs to know the
  exclusion is deliberate, not an oversight to "fix".

## 2026-12-14 — planning M002/S02

- **Decision:** S02 is classified **architectural**. Its design was
  presented in chat and approved through the questions below. — **Why:** it
  changes the reusable-workflow surface, the eval harness's credential
  handling, and the `ci-complete` contract.
- **Finding:** the installed SDK (`anthropic` 1.6.0) offers
  `Anthropic(credentials=WorkloadIdentityCredentials(identity_token_provider=…))`.
  It calls the provider on every token exchange and caches the access
  token. A provider that fetches a fresh GitHub token on each call
  therefore settles the deferred jti single-use question. Its docstring
  also says the `anthropic-workspace-id` header "is not supported for
  federation tokens".
- **Q:** WIF needs `id-token: write`, and GitHub refuses to start a called
  workflow whose job asks for more than its caller grants. How should WIF
  be offered without breaking key-only consumers? — **A:** a sibling
  workflow. `skill-evals.yml` stays key-only and unchanged, and a new
  `skill-evals-federated.yml` carries WIF, with a test keeping the shared
  job steps in sync. jk-standards' `ci.yml` switches to the sibling.
- **Q:** the live same-repo PR run in WIF mode: a throwaway probe PR, or
  defer to the ship PR? — **A:** a throwaway probe PR. Push the branch
  head to `probe/m002-wif` and open a PR marked as a probe, record its run
  ID, then close it unmerged and delete the branch.
- **Q:** verify the workspace header under WIF live, or accept the SDK's
  documentation plus a test? — **A:** accept the SDK's documentation plus a
  unit test proving the WIF path never sends the header.
- **Decision:** the federation IDs are optional `workflow_call` inputs of
  the sibling, falling back to `vars.*` on scheduled and manual runs. The
  sibling never passes `ANTHROPIC_API_KEY`, because the SDK prefers a key
  over federation and would silently shadow WIF. — **Why:** it makes WIF
  provable in S02 while the stored key still exists.
- **Decision:** the GitHub token fetch in the harness uses the standard
  library (`urllib.request`), not a new dependency, and the `anthropic`
  floor rises from `>=0.40` to `>=1.6`. — **Why:** 1.6.0 is the version
  observed to carry `WorkloadIdentityCredentials`.
- **Decision:** the fork and Dependabot skips are computed in `ci.yml`'s
  `eval-paths` job, as an `admitted` output with one `::notice` per reason.
  `ci-complete` accepts a skipped eval job only when `eval-paths` succeeded
  and reported it irrelevant or not admitted. — **Why:** this extends the
  existing guarded-skip pattern rather than inventing a second one.

## 2026-12-14 — executing M002/S02, Task 1

- **Judgment call:** the credential-mode line is not printed from the eval
  files, as the plan said, but by a workflow step that calls
  `describe_mode` before the suite (Task 2). — **Why:** `pytest -q`
  captures a passing test's stdout, so a print inside the suite would never
  reach the log the DoD box reads.
- **Judgment call:** the two client-building tests skip when `anthropic` is
  not installed. — **Why:** `anthropic` lives in the `[eval]` extra, and
  CI's offline test matrix installs only `[dev]`. This matches the
  existing judge-test pattern.
- **Judgment call:** `test_skill_selection.py` still builds one client per
  case. — **Why:** under WIF each client exchanges once, with a fresh
  GitHub token each time, so four exchanges per run are harmless, and
  sharing a client would widen the change.
- **Finding, not fixed (outside this slice):** the local `.env` holds the
  retired `ANTHROPIC_API_KEY`, so `pytest evals/` fails locally with 401.
  The user should update or delete it.
- **Reading of DoD box 1** ("`skill-evals.yml` runs in WIF mode when given
  the federation inputs and in key mode otherwise"): under the approved
  sibling design, WIF mode is `skill-evals-federated.yml` and
  `skill-evals.yml` stays key-only and byte-for-byte unchanged. The box is
  satisfied by the pair, and its wording is kept rather than rewritten
  mid-run.

## 2026-12-15 — halt in M002/S02, Task 2: the release path (unanticipated)

- **Finding:** `release.yml` calls `skill-evals.yml` with
  `secrets: inherit` on every `v*.*.*` tag push, and a tag push's `sub`
  (`…:ref:refs/tags/v…`) is not admitted by the S01 rule. Neither assess
  nor S02 planning saw it, so once S03 removes the key, releases would
  fail.
- **Q:** how should releases authenticate once the key is gone? — **A:**
  admit release tags. The user adds
  `|| claims.sub.startsWith("repo:JimAKennedy@3583121/jk-standards@1312343820:ref:refs/tags/v")`
  to the rule's condition in the Console. S02 Task 3 switches `release.yml`
  to the federated sibling. This widens the slice and is recorded as an
  assess gap: `release.yml` is added to R1's "Lands in".
- **Finding:** `skill-evals.yml`'s own weekly schedule would run beside the
  sibling's (two paid drift runs) and turn red weekly once S03 removes the
  key.
- **Q:** move the schedule to the sibling? — **A:** yes. `skill-evals.yml`
  loses `schedule` and `workflow_dispatch`, which fire only in this repo, so
  consumers are unaffected. Its `notify` job stays, for consumers'
  scheduled callers. The weekly drift watch runs under WIF from S02.
- **Pending user action:** the tag clause in the Console. It is recorded in
  S02's evidence once confirmed, and before any release relies on it.

## 2026-12-15 — executing M002/S02, Task 3

- **Judgment call:** the Dependabot skip keys on the PR's author
  (`github.event.pull_request.user.login == 'dependabot[bot]'`), not
  `github.actor`. — **Why:** the author is stable across a maintainer's
  re-run, so a re-run cannot flip the decision. The rule rejects
  Dependabot's run identity either way, so the visible skip is the honest
  outcome.
- **Judgment call:** the eval-path pattern matches both
  `skill-evals.yml` and `skill-evals-federated.yml`. — **Why:** a change to
  either workflow changes what the gate runs.

## 2026-12-15 — executing M002/S02, Task 5: rebase before the probe

- **Finding:** probe PR #147 conflicted with `main`, which had gained 11
  commits: the Dependabot and pre-commit.ci merges, #142–#146. GitHub
  therefore built no merge ref, and `CI` never started. Only
  `pre-commit.ci` reported.
- **Judgment call:** rebase `milestone/M002-federated-evals` onto
  `origin/main` now, before `/jk:ship`. No PR exists for the milestone
  branch, so nothing reviewed is rewritten. The one conflict was in
  `pyproject.toml`'s `[eval]` extra, where `main` bumped `deepeval` to
  `4.3.7` and Task 1 raised `anthropic` to `>=1.6` on the adjacent line.
  Both changes were kept. — **Why:** each side changed its own line, so
  keeping both is the only resolution. After rebasing and reinstalling
  (`deepeval` 4.3.7, `anthropic` 1.6.0): unit 610 passed, 1 skipped;
  discipline, emit-fresh and format exit 0; doc-drift against
  `origin/main` 2 mappings satisfied; gate 19 passed, 0 failed.

## 2026-12-15 — planning M002/S03

- **Q:** who deletes `ANTHROPIC_API_KEY` and `ANTHROPIC_WORKSPACE_ID` from
  the Actions and Dependabot stores? — **A:** Claude runs
  `gh secret delete` now, recording `gh secret list` before and after
  (names and dates only).
- **Q:** S03's last box needs a key-free run on the scheduled path, which
  exists only on `main` after merge. How should it be handled? —
  **A:** verify it at `/jk:close`. Before the review gate, a second probe
  PR after the deletion proves a key-free PR run. The box is reworded,
  with the user's consent, so that `/jk:close` dispatches
  `skill-evals-federated.yml` on `main` and records the run. This is
  recorded as D6 in the ledger.
- **Decision:** S03 is classified **bounded**. — **Why:** an operational
  cutover. The only code change (`ci.yml` passing the federation inputs)
  already landed in S02 Task 3 and is verified here, not rewritten.
- **Pending user action (carried from S02):** confirm that the release-tag
  clause was added to the rule's condition.
- **Pending user action:** deactivate the hand-set key from the
  2026-12-07 UTC rotation in the Claude Console.

## 2026-12-15 — release-tag clause confirmed

- **Resolved pending action:** the user confirmed that the tag clause is in
  the rule's condition. The full text is recorded in
  `evidence/M002-S02.md` and matches `docs/wif-setup.md`. Its first live
  use is the next release.
