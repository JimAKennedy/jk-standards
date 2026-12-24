---
class: plan
---

# M001/S04 plan — Slices that wait for something outside the ledger

Status: current (2026-12-24)

**Slice:** M001/S04, in `docs/plans/silent-passes/ledger.md`
**Rows:** W1, W2, W3, W4
**Classification:** bounded

## Task status

- [ ] Task 1 — the ledger check and the standard
- [ ] Task 2 — the commands

## Definition of Done

Copied from the ledger:

- [ ] The `ledger` check accepts `**Waits for:**` on a slice as prose, and
      refuses it empty
- [ ] `/jk:next`, `/jk:plan` and `/jk:auto` do not start a slice that has
      one. They name what it waits for and take the next ready slice, and
      stop only when none is ready.
- [ ] `/jk:status` and `/jk:close` do not present a waiting slice as ready
- [ ] A person records arrival by renaming the key to `**Waited for:**` and
      adding what satisfied it. The check refuses that key empty, and
      refuses a `done` slice that still has `Waits for`.
- [ ] The ledger standard defines both keys, and `/jk:assess` says when to
      write one

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `discipline` | `jk-standards all` (plus `--base origin/main`) |
| `gate` | `scripts/verify.sh` |

## Task 1 — the ledger check and the standard

**Files:** `src/jk_standards/checks/ledger.py`, `tests/test_ledger.py`,
`docs/ledger-standard.md`, `docs/checks.md` and its site mirror,
`CHANGELOG.md`.

1. Write the failing tests: `Waits for` with prose passes; `Waits for` and
   `Waited for` are each refused when empty, or when they hold only a
   comment; a `done` slice with `Waits for` fails; a `done` slice with
   `Waited for` passes.
2. Run them and see them fail, add `_check_waits` beside `_check_depends`,
   run to green.
3. Define both keys in the standard (the slice key table, a short section
   and the invariants table), and in the checks references. Run the
   validation set.

## Task 2 — the commands

**Files:** `commands/next.md`, `commands/plan.md`, `commands/auto.md`,
`commands/status.md`, `commands/close.md`, `commands/assess.md`,
`tests/test_ledger.py`.

1. Write the failing test: each of the six command files names `Waits for`.
2. State the rule in each: a slice with `Waits for` is not ready, exactly
   like an unmet `Depends`. Name it and what it waits for, take the next
   ready slice, and stop only when none is ready. Never remove or rename
   the key: that is a person's call. An `in-progress` slice that gains the
   key is not continued either.
3. Run the validation set, tick the DoD, close the rows, append evidence.
