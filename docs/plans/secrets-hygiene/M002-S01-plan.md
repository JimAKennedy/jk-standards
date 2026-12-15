---
class: plan
---

# M002/S01 plan — Observe the claims and set up federation

Status: current (2026-12-14)

**Slice:** M002/S01, in `docs/plans/secrets-hygiene/ledger.md`
**Rows:** R3, R6
**Classification:** bounded (see `M002-decisions.md`)

## Task status

- [x] Task 1 — Console-setup runbook (R6)
- [x] Task 2 — record the observed claims for all four event types (R3, first half)
- [x] Task 3 — resolve D1 and the Dependabot question in the ledger
- [x] Task 4 — Console setup performed, IDs stored as repository variables (R3, second half)

## Definition of Done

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

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `discipline` | `jk-standards all` |
| `live` | the slice's live runs, with run IDs recorded in `evidence/M002-S01.md` |

Run with `PATH="$PWD/.venv/bin:$PATH"` from the repo root.

## Task 1 — Console-setup runbook (R6)

**Files:** create `docs/wif-setup.md` (`class: gated`). Add a drift-map
mapping from `.github/workflows/oidc-claims.yml` to it, because the
runbook's first step is that workflow. M002/S02 adds `skill-evals.yml` as
a source once that workflow reads the variables the runbook creates.

**Content:**
- why the rule is written against observed claims (the immutable `sub`
  format);
- the prerequisites (an org admin, the target workspace);
- the Console path (**Workload identity** → **Connect workload** →
  **GitHub Actions**) for the issuer, service account and rule;
- this repo's rule as the worked example (the approved shape from
  `M002-decisions.md`), with `workspace:inference` and a 3600-second
  lifetime;
- the issuer's 1-hour default maximum JWT lifetime;
- storing the rule, organization and service-account IDs as repository
  variables with `gh variable set` (identifiers, not credentials);
- verification on the authentication-history tab and its failure reasons;
- the Admin API note (later `workspace:inference` issuers and rules can be
  managed through the Admin API with an OAuth token).

Where Anthropic's pages do not document a Console label, the runbook says
so rather than inventing one.

**Validate:** `discipline` exit 0. **Commit** with `Slice: M002/S01`,
`Rows: R6`.

## Task 2 — record the observed claims (R3, first half)

**Waits for:** Monday 2026-12-14 (UTC), when the scheduled run and the
weekly Dependabot PR happen.

Create `evidence/M002-S01.md` with the decoded claims (minus `jti`, `iat`,
`exp` and `nbf`) for each event type, with run IDs:
- push to `main`: 47974290058;
- a same-repo PR: 47973981509;
- the first `schedule` run of `oidc-claims.yml`;
- the first Dependabot PR's CI run. If the run got no token, record the
  notice line.

Record whether Dependabot obtained a token.

## Task 3 — resolve D1 and the Dependabot question

Using Task 2's evidence, write the D1 resolution under "Decisions adopted
at assess":
- stays (b) if `actor_id` separates a same-repo PR from others; otherwise
  falls back to (a), with the reason.

Record the Dependabot outcome in this file's decisions for S02/R5:
- admit Dependabot (for example `actor` `dependabot[bot]`) only if it
  obtained a token and admitting it is safe;
- otherwise a visible skip.

Add the clause to the rule text in the runbook if Dependabot is admitted.

## Task 4 — Console setup and repository variables (R3, second half)

**Performed by the user**, following `docs/wif-setup.md`.

Record in the evidence:
- the rule's parameters: `claims`, `condition`, scope, lifetime and
  workspace binding (no secret values; the IDs are identifiers);
- `gh variable list` output;
- the authentication-history check, if a test exchange was made.

Tick R3 and R6, the definition-of-done boxes, and set the slice to done.
