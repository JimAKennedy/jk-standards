---
class: plan
---

# M002/S02 plan — WIF credential mode

Status: current (2026-12-15)

**Slice:** M002/S02, in `docs/plans/secrets-hygiene/ledger.md`
**Rows:** R1, R2, R4, R5, R8
**Classification:** architectural; design approved (see `M002-decisions.md`, 2026-12-14)

## Task status

- [x] Task 1 — credential selection in the eval harness (R2)
- [x] Task 2 — the `skill-evals-federated.yml` sibling workflow (R1)
- [x] Task 3 — `ci.yml`: switch to the sibling, fork and Dependabot skips (R4, R5)
- [x] Task 4 — docs and changelog for both modes (R8)
- [x] Task 5 — live probe PR in WIF mode; slice done

## Definition of Done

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

The first box is met by the approved sibling design: WIF mode is the
sibling `skill-evals-federated.yml`, and `skill-evals.yml` itself stays
key-only and unchanged. The box's wording is kept, and the reading is
recorded in the decisions file.

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `discipline` | `jk-standards all` (plus `--base main` for the drift and status arms) |
| `emit-fresh` | `jk-standards emit all --check` |
| `gate` | `scripts/verify.sh` |
| `live` | the probe PR's CI run ID and log lines in `evidence/M002-S02.md` |

## Task 1 — credential selection in the eval harness (R2)

**Files:**
- create `evals/harness/credentials.py`
- modify `evals/test_skills_eval.py` and `evals/test_skill_selection.py`
- modify `pyproject.toml` (`anthropic>=1.6`)
- add the tests to `tests/test_eval_harness.py`
- touch `docs/skill-evals.md` (the drift map ties `evals/**` to it)

**Contract:**
- `credential_mode(environ) -> "wif" | "key" | None`:
  - `"wif"` when `ANTHROPIC_FEDERATION_RULE_ID`, `ANTHROPIC_ORGANIZATION_ID`,
    `ACTIONS_ID_TOKEN_REQUEST_URL` and `ACTIONS_ID_TOKEN_REQUEST_TOKEN` are
    all set;
  - else `"key"` when `ANTHROPIC_API_KEY` is set;
  - else `None`.
- `github_identity_token(environ)` requests a fresh token from
  `ACTIONS_ID_TOKEN_REQUEST_URL&audience=https://api.anthropic.com`
  (bearer: the request token). It returns the `value` and never logs it.
  An error raises without echoing the token or the response.
- `client_from_env(environ=None)`:
  - WIF mode → `anthropic.Anthropic(credentials=WorkloadIdentityCredentials(identity_token_provider=<fresh fetch per call>, federation_rule_id, organization_id, service_account_id=<optional>))`,
    with no `default_headers` (no workspace header);
  - key mode → today's construction, with the header when
    `ANTHROPIC_WORKSPACE_ID` is set;
  - neither → `RuntimeError`.
- `describe_mode(environ)` returns a one-line string naming the mode, with
  no values. Both eval files print it once.
- Both eval files skip when `credential_mode(os.environ) is None`, with the
  reason naming both credentials.

**Tests:**
- mode precedence;
- the header is present only in key mode;
- the WIF provider fetches anew on each call (a fake opener counts calls);
- the provider's errors never contain the token;
- `client_from_env` raises with no credential.

## Task 2 — `skill-evals-federated.yml` (R1)

**Files:**
- create `.github/workflows/skill-evals-federated.yml`;
- create `tests/test_skill_evals_workflows.py`;
- add mappings from both skill-evals workflows to `docs/wif-setup.md` in
  `.github/docs-drift-map.yml`;
- update README §3 (seven becomes eight workflows) and `wif-setup.md`
  (pointer to the sibling).

**Shape:** a copy of `skill-evals.yml`'s `eval` and `notify` jobs, with
these differences:
- `workflow_call` inputs `federation-rule-id`, `organization-id` and
  `service-account-id` (strings, default "");
- the eval job's permissions are `contents: read` and `id-token: write`;
- the guard step requires the rule and organization IDs and the runner's
  OIDC request URL, and fails loudly naming each missing piece;
- the suite step's env sets `ANTHROPIC_FEDERATION_RULE_ID: ${{ inputs.federation-rule-id || vars.ANTHROPIC_FEDERATION_RULE_ID }}`
  (and the same for the other two) and does **not** set
  `ANTHROPIC_API_KEY` or `ANTHROPIC_WORKSPACE_ID`;
- schedule and dispatch triggers as in the original.

**Tests:**
- the sibling requests `id-token: write` and the original does not;
- the sibling never references `ANTHROPIC_API_KEY` or the secrets context;
- the steps shared with the original are identical by name and `uses`/`run`
  (checkout, setup-python, install, upload), and the notify jobs match.

## Task 3 — `ci.yml` (R4, R5)

- `skill-evals` calls `./.github/workflows/skill-evals-federated.yml`, with
  inputs from `vars.*` and no secrets.
- The header comment's callee list names its `id-token: write` need.
- `eval-paths` gains an `admitted` output:
  - `false` with `::notice::` for a fork PR
    (`github.event.pull_request.head.repo.full_name != github.repository`);
  - `false` with `::notice::` naming D5 and the push-your-own-branch
    recovery for `github.actor == 'dependabot[bot]'`;
  - `true` otherwise.
- `skill-evals.if` requires `relevant == 'true' && admitted == 'true'`.
- `ci-complete` accepts `skipped` only when `eval-paths` succeeded and
  `relevant != 'true'` or `admitted != 'true'`.
- The eval-path regex gains the sibling's file.
- Tests: the call, its inputs, the no-secrets rule, both notices, and the
  `ci-complete` guard text.
- `workflow-permissions` stays green.

## Task 4 — docs and changelog (R8)

`docs/skill-evals.md` gets a credential-modes section covering:
- key mode versus the sibling;
- the caller's `id-token: write`;
- the IDs as variables;
- the fork and Dependabot skips (D5);
- the workspace-header finding.

It also gets the CHANGELOG `[Unreleased]` entry, and the site's skill-evals
or adoption page wherever the drift gates require it.

## Task 5 — live probe and slice close

1. Push the branch head to `probe/m002-wif` and open a PR titled "probe:
   M002 WIF live run — do not merge".
2. Wait for CI. Record in `evidence/M002-S02.md`:
   - the run ID;
   - the `skill-evals` result;
   - the log line naming `credential mode: wif`.
3. Close the PR unmerged and delete the branch.
4. Tick the rows and the DoD, and set the slice to done.
