---
class: plan
---

# M001/S01 plan — Generated docs that share a generator

Status: current (2026-12-24)

**Slice:** M001/S01, in `docs/plans/silent-passes/ledger.md`
**Rows:** G1, G2, G3, G4
**Classification:** bounded

## Task status

- [ ] Task 1 — snapshot, group by command, restore

## Definition of Done

Copied from the ledger:

- [ ] With two docs written by one command, drift in either one is
      reported, whichever is listed first
- [ ] Every configured doc has its original content after the check,
      whether the check passes, finds drift or a generator fails
- [ ] Each distinct command runs once per check
- [ ] The module docstring and the checks reference describe what is
      restored: the configured docs, not other files a generator writes

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `discipline` | `jk-standards all` (plus `--base origin/main`) |
| `gate` | `scripts/verify.sh` |

## Task 1 — snapshot, group by command, restore

**Files:** `src/jk_standards/checks/generated_freshness.py`,
`tests/test_checks.py`, `docs/checks.md`,
`site/src/content/docs/reference/checks.mdx`, `CHANGELOG.md`.

1. Write the failing tests in `tests/test_checks.py`, each with real files
   and shell commands:
   - two docs on one command, each stale in turn: exit count 1, the right
     doc named, both files byte-identical afterwards;
   - a passing run and a failing generator that writes before it fails both
     leave every configured doc as it was;
   - a command shared by two docs runs once (it appends to a log file);
   - a doc that was missing is reported, and is absent again afterwards;
   - an exception raised while a command runs still restores the docs.
2. Run them and see them fail.
3. Implement in `run()`: read every configured doc into a dict (`None` when
   missing); group entries by command in first-seen order; for each group
   run the command once inside `try`/`finally`, collect the regenerated
   bytes, and restore every configured doc in the `finally`. Then report
   per entry with the existing messages.
4. Update the module docstring, both checks references and the CHANGELOG:
   the configured docs are restored, other files a generator writes are not.
5. Run the validation set, tick the DoD, close the rows, append evidence.
