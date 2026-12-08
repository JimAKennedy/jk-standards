---
class: plan
---

# M001/S01 plan — Claims diagnostic workflow

Status: current (2026-12-07)

**Slice:** M001/S01, in `docs/plans/secrets-hygiene/ledger.md`
**Rows:** C1
**Classification:** bounded (see `M001-decisions.md`)

## Task status

- [x] Task 1 — `jk-standards oidc-claims` decoder and its CLI docs
- [x] Task 2 — reusable `oidc-claims.yml` and its consumer docs
- [x] Task 3 — wire the diagnostic into `ci.yml` and `ci-complete`

## Definition of Done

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

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `discipline` | `jk-standards all` |
| `gate` | `scripts/verify.sh` |

Run every command from the repo root with the venv's binaries first on
`PATH` (`PATH="$PWD/.venv/bin:$PATH"`), so `jk-standards`, `pytest` and
`pre-commit` resolve to this checkout's editable install.

## Task 1 — `jk-standards oidc-claims` decoder and its CLI docs

**Consumes:** nothing. **Produces:** the `jk-standards oidc-claims` verb, which
Task 2's workflow pipes the token response into.

**Files:**
- create `src/jk_standards/oidc_claims.py`
- modify `src/jk_standards/cli.py` (verb dispatch)
- create `tests/test_oidc_claims.py`
- modify `docs/configuration.md` (`## CLI` block),
  `site/src/content/docs/reference/configuration.mdx` (its CLI block), and
  `ARCHITECTURE.md` (the **CLI** component bullet). `cli.py` is mapped to
  all three in `.github/docs-drift-map.yml`, so `doc-drift` fails the
  branch without them.

**Behaviour contract** (the tests encode exactly this):
- `main(argv)` reads all of stdin.
- If stdin parses as a JSON object containing a string `value`, that string
  is the token (GitHub's token-endpoint response shape). If it parses as a
  JSON object **without** `value`, it is a token-service error: print
  `oidc-claims: no token issued — <message>` to stdout, using the object's
  `message` field (or `"no value in response"` when there is none), and
  return 1.
- Otherwise the stripped stdin is treated as a raw compact JWT.
- A token that does not have exactly three dot-separated segments, or whose
  payload segment is not base64url-encoded JSON, causes a single line
  `oidc-claims: malformed token input` on stderr and a return of 2. The
  input is never echoed.
- On success, print a header line `OIDC claims (decoded payload only — the
  token itself is never printed):`, then the payload claims as
  `json.dumps(claims, indent=2, sort_keys=True)`, and return 0. The
  signature is not verified. This is a diagnostic, and the module
  docstring says so.
- `decode_claims(token: str) -> dict` is the public pure function, with a
  `ValueError` on malformed input. `main` is the only I/O.
- Output never contains the token, its header segment, its payload segment,
  or its signature segment.

**Steps:**
1. Write `tests/test_oidc_claims.py`. Build a fake JWT in a helper
   `_jwt(claims)`: base64url (no padding) of
   `{"alg":"RS256","typ":"JWT"}`, of `json.dumps(claims)`, and of the bytes
   `b"fake-signature-bytes"`, joined with `.`. Cases:
   - `test_decodes_raw_jwt_claims`: returns 0, and the output includes
     `"repository": "o/r"` and `"sub":`.
   - `test_decodes_token_endpoint_response`: stdin is `json.dumps({"value": tok})`.
   - `test_never_prints_token_or_segments`: for both input forms, combined
     stdout+stderr contains none of the full token, the header segment, the
     payload segment, or the signature segment.
   - `test_error_response_reports_and_returns_1`: stdin is
     `{"message":"Unable to get ACTIONS_ID_TOKEN_REQUEST_URL"}`; returns 1,
     and stdout contains `no token issued` and the message.
   - `test_malformed_input_returns_2_without_echo`: stdin is `not.a-jwt`, and
     also `a.b` (two segments); returns 2, and the input string does not
     appear in the output.
   - `test_claims_sorted_and_header_present`: the header line comes first and
     the keys are emitted in sorted order.
   - `test_cli_dispatches_oidc_claims_verb`: `jk_standards.cli.main(["oidc-claims"])`
     with stdin patched (`monkeypatch.setattr("sys.stdin", io.StringIO(...))`)
     returns 0.
2. Run `pytest -q tests/test_oidc_claims.py`. It fails on the missing
   module (ImportError), which is the right reason.
3. Implement `src/jk_standards/oidc_claims.py` with the SPDX/copyright
   header used by other modules, a module docstring stating the
   no-signature-verification and never-print guarantees, `decode_claims`
   (docstring), and `main(argv: list[str] | None = None) -> int`
   (docstring). Use an `argparse` parser with `prog="jk-standards oidc-claims"`
   and no options beyond `--help`.
4. In `cli.py`, add a dispatch block after `install-commands`:
   `claims_argv = _extract_verb_argv(raw, "oidc-claims")`; if it is not
   `None`, `return oidc_claims.main(claims_argv)`. Import `oidc_claims`
   alongside `skills_install`.
5. Run `pytest -q tests/test_oidc_claims.py`; all cases pass.
6. Add to the `## CLI` block in `docs/configuration.md`, and to the same
   block in `site/src/content/docs/reference/configuration.mdx`:
   ```
   jk-standards oidc-claims    # decode a GitHub Actions OIDC token (raw JWT
                               # or token-endpoint JSON) from stdin and print
                               # its claims only; exit 1 = no token issued
   ```
   In `ARCHITECTURE.md`'s **CLI** bullet, name the `oidc-claims` verb
   alongside the other non-check verbs it lists. If the bullet lists none,
   add one clause saying the CLI also dispatches the `emit`,
   `install-skills`, `install-commands` and `oidc-claims` verbs.
7. Run `jk-standards emit all`, then `jk-standards doc-coverage`. If
   doc-coverage reports the new module against the baseline, run
   `jk-standards doc-coverage --update-baseline` and stage
   `baselines/doc-coverage.json`.
8. **Check (`unit`, `discipline`):** `pytest -q` exits 0;
   `jk-standards emit all --check` exits 0; `jk-standards all` exits 0.
   Then run `format` and `gate`.

## Task 2 — Reusable `oidc-claims.yml` and its consumer docs

**Consumes:** Task 1's `jk-standards oidc-claims` verb. **Produces:** the
workflow Task 3 calls.

**Files:**
- create `.github/workflows/oidc-claims.yml`
- create `tests/test_oidc_claims_workflow.py`
- modify `README.md` (§3 "Reusable CI workflows")
- modify `site/src/content/docs/how-to/adopt-in-a-repo.mdx` (an optional
  step after Step 5)
- modify `CHANGELOG.md` (new `## [Unreleased]` section above `## [0.19.0]`,
  `### Added` entry)

**Workflow shape:**
- **Header comment:** a consume-from-a-pinned-tag example in the style of
  `doc-discipline.yml`, showing the caller granting `id-token: write`.
  Explain that the output is what federation rules (Anthropic WIF, cloud
  OIDC) should be written against, and mention GitHub's post-2026-07-15
  immutable `sub` format for new repos.
- **`on:`:** `workflow_call` with inputs `toolkit-ref` (string, default
  `main`), `audience` (string, default `""`, meaning GitHub's default
  audience) and `python-version` (string, default `"3.12"`); plus
  `schedule: - cron: "17 6 * * 1"` and `workflow_dispatch`.
- **Top-level `permissions:`:** `contents: read`, `id-token: write`.
- **One job, `claims`,** on `ubuntu-latest`:
  1. `actions/setup-python` pinned to the same SHA as `doc-discipline.yml`
     (`6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0`), with
     `python-version: ${{ inputs.python-version || '3.12' }}`.
  2. `pip install "git+https://github.com/JimAKennedy/jk-standards@${{ inputs.toolkit-ref || 'main' }}"`.
  3. Step "Decode this run's OIDC claims", with `env: AUDIENCE:
     ${{ inputs.audience }}`. Its run script:
     ```bash
     echo "event=${GITHUB_EVENT_NAME} actor=${GITHUB_ACTOR} ref=${GITHUB_REF}"
     if [ -z "${ACTIONS_ID_TOKEN_REQUEST_URL:-}" ]; then
       echo "::notice::oidc-claims: no OIDC token available to this run (event=${GITHUB_EVENT_NAME}, actor=${GITHUB_ACTOR})"
       exit 0
     fi
     url="${ACTIONS_ID_TOKEN_REQUEST_URL}"
     if [ -n "${AUDIENCE}" ]; then url="${url}&audience=${AUDIENCE}"; fi
     rc=0
     curl -sS -H "Authorization: Bearer ${ACTIONS_ID_TOKEN_REQUEST_TOKEN}" "${url}" \
       | jk-standards oidc-claims || rc=$?
     if [ "$rc" -eq 1 ]; then
       echo "::notice::oidc-claims: token request refused for this run (event=${GITHUB_EVENT_NAME}, actor=${GITHUB_ACTOR})"
       exit 0
     fi
     exit "$rc"
     ```
     No checkout step: the job reads nothing from the caller's tree.

**Steps:**
1. Write `tests/test_oidc_claims_workflow.py`. It loads the workflow with
   `yaml.safe_load`, reading the `on` key as `True` because YAML parses a
   bare `on` as a boolean, the same way the other workflow tests do.
   Cases:
   - `test_triggers`: `workflow_call` with the three inputs, `audience`
     defaulting to `""`, plus `schedule` and `workflow_dispatch`.
   - `test_permissions`: top level is exactly `{"contents": "read",
     "id-token": "write"}`.
   - `test_token_piped_never_held_or_echoed`: the decode step's `run`
     contains `| jk-standards oidc-claims`. It does not contain `set -x`,
     `jq`, a `$(curl` command substitution, or any `echo` line that
     references `ACTIONS_ID_TOKEN_REQUEST_TOKEN`.
   - `test_no_token_paths_pass`: the run script contains the
     unset-`ACTIONS_ID_TOKEN_REQUEST_URL` early `exit 0` and the
     `rc -eq 1` notice branch.
2. Run `pytest -q tests/test_oidc_claims_workflow.py`. It fails because the
   workflow file is missing.
3. Create `.github/workflows/oidc-claims.yml` exactly per the shape above.
4. Run `pytest -q tests/test_oidc_claims_workflow.py`; it passes.
5. In README §3, change "Five `workflow_call` workflows ship today" to
   "Seven", and add one sentence each:
   - for `skill-evals.yml`: the LLM-judged skill-eval gate, run weekly as a
     drift watch;
   - for `oidc-claims.yml`: prints a run's decoded OIDC claims and never the
     token, so a federation rule is written against observed claims rather
     than documentation examples, which matters for repos created after
     GitHub's 2026-07-15 `sub` format change.
6. In `adopt-in-a-repo.mdx`, add `## Step 5b (optional) — Observe your OIDC
   claims` after Step 5. Give a caller example with `permissions:
   id-token: write` and `uses:
   JimAKennedy/jk-standards/.github/workflows/oidc-claims.yml@<tag>`, and
   one paragraph on why rules are written against observed claims.
7. Add `## [Unreleased]` above `## [0.19.0]` in `CHANGELOG.md`, with an
   `### Added` entry for the `oidc-claims.yml` reusable workflow and the
   `jk-standards oidc-claims` verb that cites
   `docs/plans/secrets-hygiene/ledger.md`.
8. **Check (`unit`, `discipline`):** `pytest -q` exits 0;
   `jk-standards all` exits 0 (`action-pinning` and `workflow-permissions`
   pass over the new file). Then run `format` and `gate`.

## Task 3 — Wire the diagnostic into `ci.yml` and `ci-complete`

**Consumes:** Task 2's workflow. **Produces:** the jk-standards runs that
M002/S01 reads claims from (push to `main`, same-repo PRs, Dependabot PRs).
The workflow's own `schedule` and `workflow_dispatch` cover the rest.

**Files:**
- modify `.github/workflows/ci.yml`
- modify `tests/test_oidc_claims_workflow.py`

**Steps:**
1. Add to `tests/test_oidc_claims_workflow.py`:
   - `test_ci_calls_diagnostic`: `ci.yml` has a job `oidc-claims-smoke`
     with `uses: ./.github/workflows/oidc-claims.yml`,
     `with.toolkit-ref == "${{ github.sha }}"` and
     `with.audience == "https://api.anthropic.com"`.
   - `test_ci_complete_requires_diagnostic`: `oidc-claims-smoke` is in
     `jobs.ci-complete.needs`, and the `ci-complete` run script contains
     `needs.oidc-claims-smoke.result`.
2. Run `pytest -q tests/test_oidc_claims_workflow.py`. The two new cases
   fail.
3. In `ci.yml`:
   - add the callee and its scope to the header comment listing callees
     and the scopes they need (`oidc-claims.yml -> id-token: write`);
   - add the job `oidc-claims-smoke` after `secrets-scan`, with a comment
     saying it records this repo's claims per event for M002 federation
     rules and never fails on a run that cannot obtain a token;
   - append `oidc-claims-smoke` to `ci-complete.needs`, and add
     `[[ "${{ needs.oidc-claims-smoke.result }}" != "success" ]] || \`
     to the failure condition, beside the `secrets-scan` line.
4. Run `pytest -q tests/test_oidc_claims_workflow.py`; it passes.
5. **Check (`unit`, `discipline`, `gate`):** `pytest -q` exits 0;
   `jk-standards all` exits 0 (`workflow-permissions` passes over the new
   `uses:` line, because `ci.yml` already grants `id-token: write`);
   `scripts/verify.sh` exits 0; `pre-commit run --all-files` exits 0.
6. Tick C1 `done`, tick every DoD box in the ledger and in this plan, and
   set the slice `Status: done`. Then run `jk-standards ledger`.

## Self-review

- **DoD coverage:**
  - reusable workflow with caller-supplied audience, decoded claims only,
    and a never-printed test → Tasks 1 and 2
    (`test_never_prints_token_or_segments`,
    `test_token_piped_never_held_or_echoed`);
  - calls on push to `main`, `pull_request`, `workflow_dispatch`, and the
    weekly schedule → Task 3 (push and PR, via `ci.yml`) and Task 2 (its own
    `schedule` and `workflow_dispatch`);
  - `workflow-permissions` passes → Task 3, step 5;
  - consumer docs and the reason for observed claims → Task 2, steps 5–6.
- **Row coverage:** C1 is closed by Task 3, step 6. Its Verification
  (decoder pytest cases including the never-printed case;
  `workflow-permissions` green over `ci.yml`) is produced by Task 1, step 1
  and Task 3, step 5.
- **Placeholders:** none. Every file, test name, command and SHA is
  spelled out. The `<tag>` in the mdx example is user-facing documentation
  syntax for "your pinned release", not a gap in the plan.
- **Name consistency:** these names are the same in every task:
  - the `oidc-claims` verb, `oidc_claims.py`, `decode_claims` and `main`;
  - the `oidc-claims.yml` workflow and its `claims` job;
  - the `oidc-claims-smoke` job in `ci.yml`.
