---
class: plan
---

# M002 decisions

Status: current (2026-12-07)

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
