---
class: plan
---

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
