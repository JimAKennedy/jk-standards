---
class: plan
---

# M001 report — OIDC claims diagnostic

Status: current (2026-12-07)

Review record for milestone M001 of `docs/plans/secrets-hygiene/ledger.md`,
generated at the `/jk:auto` review gate. The next step is a human reading
this and choosing `/jk:ship`.

**Vision:** Any repo that adopts jk-standards can see exactly what its GitHub
Actions OIDC tokens claim for each kind of run, without ever exposing a token,
and jk-standards itself runs the diagnostic on every event type that will
later authenticate to Anthropic.

**Branch:** `milestone/M001-oidc-claims` (5 commits on top of `main`, which
already carries the ledger; not yet pushed).

## Slices

| Slice | Title | Rows | Status |
|---|---|---|---|
| M001/S01 | Claims diagnostic workflow | C1 done | done |

## Definition of done

Every box in the slice is checked, in both the ledger and the plan. None was
reworded mid-run.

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

## Validation

From `evidence/M001-S01.md`, as run after the final task:

| Slice | Token | Result |
|---|---|---|
| M001/S01 | format | `pre-commit run --all-files` exit 0 |
| M001/S01 | unit | pytest: 588 passed, 1 skipped |
| M001/S01 | discipline | `jk-standards all` exit 0; workflow-permissions: 10 calls within the caller's grant |
| M001/S01 | gate | `scripts/verify.sh`: 19 passed, 0 failed, 4 skipped (CI-only) |

Each task's new tests were seen failing for the right reason before the
implementation landed:
- Task 1: `ImportError` (the module did not exist yet).
- Task 2: `FileNotFoundError` (the workflow file did not exist yet).
- Task 3: `KeyError: 'oidc-claims-smoke'` (`ci.yml` had no such job yet).

## Traceability

Every branch commit carries a `Slice:` line. None is untraced:

- `4b0c96d` plan: M001/S01 plan and decisions (secrets-hygiene) — Slice: M001/S01
- `01da5c7` docs: correct secrets-hygiene assess and planning dates to 2026-12-07 — Slice: M001/S01
- `08baf90` feat: `jk-standards oidc-claims` — decode an OIDC token, never print it (M001/S01) — Slice: M001/S01
- `980bff3` feat: reusable oidc-claims.yml workflow (M001/S01) — Slice: M001/S01
- `cdabc04` feat: run the OIDC-claims diagnostic in CI; slice done (M001/S01) — Slice: M001/S01, Rows: C1

## Things a reviewer should look at twice

- **The real proof is the first CI run on this branch's PR.** Locally, only
  the decoder and the workflow's shape can be tested. Whether GitHub issues
  a token to `oidc-claims-smoke`, and what it claims, first shows up when
  the PR runs. A same-repo PR should print decoded claims. A failure there
  would point at the token-request step, not the decoder. Dependabot and
  scheduled runs appear only after merge to `main`, which is M002/S01's job
  to record.
- **The diagnostic is a new job required by `ci-complete`.** It is designed
  never to fail a PR because a token is missing (notice and exit 0), but it
  does fail on a decoder error (exit 2) or a network failure in `curl`.
  That is deliberate (a broken diagnostic should be loud), and it is also a
  new way for CI to go red.
- **Date correction.** The ledger, decisions file and plan were first
  written dated 2026-12-08, taken from GitHub's UTC secret timestamps,
  while the local date was 2026-12-07. Commit `01da5c7` corrects them. The
  UTC timestamps are kept, labelled as UTC, only where they record when the
  secret stores were updated. Both are noted in the decisions file.
- **README §3's workflow count.** It said "Five", was already wrong
  (`skill-evals.yml` made six), and now says "Seven". The `count-drift`
  check doesn't cover workflow counts, so nothing would have caught the
  original error.
- **The consumer example pins `@<tag>`,** not a real version, because no
  release contains `oidc-claims.yml` yet. M005/S02 bumps the adoption pins
  at release.
- **Pre-existing, not fixed here:** an info-level shellcheck note (SC2086)
  in `ci.yml`'s `eval-paths` step, identical on `main`. It is worth a
  one-line separate fix.
- **Commit-message trailers.** As in this repo's earlier ledger commits,
  the `Plan:`/`Slice:`/`Rows:` lines are a paragraph followed by a separate
  `Co-Authored-By:` paragraph. `git log --grep="Slice: M001/S01"` resolves
  them, but `git interpret-trailers` sees only the last paragraph as
  trailers. This matches the existing convention and is not new here.
- **Judgment calls made in flight** (all in the decisions file below): no
  SPDX header on the new module, the inline handling of `on:` read as
  `True` in the workflow test, the regenerated `doc-coverage.json` fixture,
  and the CHANGELOG sentence held back until Task 3.

## Decisions (verbatim from M001-decisions.md)


# M001 decisions

Status: current (2026-12-07)

Append-only record of every question, answer, and choice made on the user's
behalf while planning and executing M001 (secrets-hygiene: OIDC claims
diagnostic), per `/jk:auto`.

## 2026-12-07 — planning M001/S01

- **Q:** Approve the S01 design: the decoder is a new `jk-standards
  oidc-claims` CLI subcommand (so a test can prove the token is never
  printed), called from a reusable `oidc-claims.yml` that passes with a
  "no token" report rather than failing? — **A:** Approve.
- **Q:** What should the `audience` input default to? — **A:** GitHub's
  default (empty input). `ci.yml` passes `https://api.anthropic.com`
  explicitly.
- **Q:** What happens to the untracked `VISION-secrets-hygiene.md` and
  `PROPOSAL-openspec-split.md`? — **A:** Leave them untracked. The run
  stages only explicit paths.
- **Decision:** S01 is classified **bounded**. — **Why:** it follows the
  existing reusable-workflow pattern (`toolkit-ref` input, pip-from-git,
  SHA-pinned actions, a smoke call from `ci.yml`) and changes no existing
  interface.
- **Decision:** The workflow schedules itself (`schedule`, on the same
  Monday cron as `skill-evals.yml`) rather than adding a schedule to
  `ci.yml`. — **Why:** `skill-evals.yml` already sets this pattern, and a
  scheduled `ci.yml` would re-run the whole CI weekly.
- **Decision:** CLI exit codes: 0 means claims decoded; 1 means stdin held a
  token-service error response, which is reported; 2 means malformed input.
  The workflow turns 1 into a passing "no token issued" notice and lets 2
  fail. — **Why:** a refused token is the diagnostic finding M002/S01 needs
  (R5), but a decoder bug must be loud. This follows the CLI's
  0/1/2 convention.
- **Decision:** The token response is piped from `curl` straight into the
  decoder, so the raw token is never held in a shell variable, never
  echoed, and never extracted with `jq`. — **Why:** the "never printed"
  guarantee then rests on the tested decoder alone.
- **Decision:** README §3's "Five `workflow_call` workflows ship today" is
  corrected in this slice. It was already stale (`skill-evals.yml` made
  six), and the new workflow makes seven. — **Why:** the slice has to edit
  that sentence anyway to describe its own deliverable, and leaving a count
  it knows is wrong would be dishonest.

## 2026-12-07 — executing M001/S01, Task 1

- **Judgment call:** `oidc_claims.py` carries no SPDX/copyright header,
  although the plan said "the header used by other modules". — **Why:**
  only `skills_install.py` has one, because it is adapted from nfr-review.
  Every other module starts directly with its docstring, so the plan's
  premise was wrong and matching the majority convention is obviously
  right.
- **Judgment call:** refreshed the `Status:` anchors in
  `docs/configuration.md` and `reference/configuration.mdx` to 2026-12-07.
  — **Why:** `status-prose` requires it for a substantive edit to a gated
  doc.
- **Judgment call:** the plan commit regenerated
  `site/src/generated/doc-coverage.json`. — **Why:** the plan's prose
  ("Row coverage") flips the doc-coverage mention signal for
  `checks/ledger.py`'s `Row` class, because plan docs sit under a doc
  root. This is benign, and folded into the plan commit before it was
  pushed.
- **Correction:** the ledger, this file and the plan were first dated
  2026-12-08, taken from GitHub's UTC secret timestamps. The local date is
  2026-12-07. They were corrected in a dedicated commit, with the UTC
  timestamps kept and labelled where they record the secret updates.

## 2026-12-07 — executing M001/S01, Task 2

- **Judgment call:** `tests/test_oidc_claims_workflow.py` reads the
  workflow's `on:` key as `wf.get("on", wf.get(True))`, with a comment. —
  **Why:** the plan said "the same way the other workflow tests do", but no
  existing test loads a workflow's `on:` key. The YAML-1.1 boolean
  behaviour it names is real, so handling it inline is obviously right.
- **Judgment call:** the consumer example in `adopt-in-a-repo.mdx` pins
  `@<tag>` and `toolkit-ref: <tag>` ("the first release that ships it")
  rather than a real version. — **Why:** no released tag contains
  `oidc-claims.yml` yet, so a concrete pin such as `v0.19.0` would resolve
  (and pass `release-pins`) while pointing at a release without the file.
  M005/S02 bumps the adoption pins at release.
- **Judgment call:** the CHANGELOG entry leaves out "this repo's `ci.yml`
  calls it". — **Why:** Task 3 is what wires the call, so that sentence is
  added in Task 3's commit, to stay true at each commit.

## 2026-12-07 — executing M001/S01, Task 3

- **Judgment call:** the info-level actionlint/shellcheck note (SC2086) in
  `ci.yml`'s existing `eval-paths` step is left as is. — **Why:** it is
  identical on `main`, outside this slice, and fixing it would widen the
  diff. It is listed in the M001 report for a separate fix.
