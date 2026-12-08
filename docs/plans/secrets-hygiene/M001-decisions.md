---
class: plan
---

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
