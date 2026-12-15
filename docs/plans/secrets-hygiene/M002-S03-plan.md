---
class: plan
---

# M002/S03 plan — Cut over and retire the key

Status: current (2026-12-15)

**Slice:** M002/S03, in `docs/plans/secrets-hygiene/ledger.md`
**Rows:** R7 (I1 and D3 are already `accepted`)
**Classification:** bounded (see `M002-decisions.md`, 2026-12-15)

## Task status

- [ ] Task 1 — empty both secret stores
- [ ] Task 2 — a key-free PR run, through a second probe PR
- [ ] Task 3 — the old key deactivated in the Console (user)
- [ ] Task 4 — verify the wiring; close the slice

## Definition of Done

- [ ] `ci.yml` passes the federation inputs to `skill-evals.yml`
- [ ] `ANTHROPIC_API_KEY` and `ANTHROPIC_WORKSPACE_ID` are deleted from both
      the Actions and the Dependabot stores, and a fresh PR run afterwards is
      still green (run ID recorded)
- [ ] The key set by hand at the 2026-12-07 UTC rotation is deactivated in the Claude Console
- [ ] The key-free scheduled-path run is handed to `/jk:close` (D6): after
      merge, it dispatches `skill-evals-federated.yml` on `main` and records
      the run ID in this slice's evidence

## Validation

| Token | Command |
|---|---|
| `live` | `gh secret list` (both stores), the probe run ID, the user's Console confirmation |
| `discipline` | `jk-standards all` |

## Task 1 — empty both secret stores

Record `gh secret list` and `gh secret list --app dependabot` (names and
dates). Then run `gh secret delete` for `ANTHROPIC_API_KEY` and
`ANTHROPIC_WORKSPACE_ID` in each store, and record both lists again; both
should be empty of Anthropic entries. Values are never read or printed.

## Task 2 — a key-free PR run

Push the branch head to `probe/m002-keyless` and open a PR titled "probe:
M002 key-free run — do not merge". Record:
- the CI run ID;
- the federated eval result and its `credential mode: wif` line;
- `ci-complete`.

Close the PR unmerged and delete the branch.

## Task 3 — deactivate the old key (user)

The user deactivates the key set by hand on 2026-12-07 (UTC) in the
Claude Console. Record their confirmation; no key value or ID is needed.

## Task 4 — verify the wiring and close

Assert from the tree that `ci.yml` and `release.yml` call the sibling with
`vars.*` inputs and no `secrets:`. `tests/test_skill_evals_workflows.py`
already locks this from S02, so re-run it and record the result. The
DoD's "`skill-evals.yml`" names the eval gate the caller uses, which is
the sibling since S02 (recorded reading).

Then tick R7 and the DoD, and set the slice to done.
