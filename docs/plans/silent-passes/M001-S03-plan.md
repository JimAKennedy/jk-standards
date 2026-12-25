---
class: plan
---

# M001/S03 plan — Trailers that name the doc they excuse

Status: current (2026-12-24)

**Slice:** M001/S03, in `docs/plans/silent-passes/ledger.md`
**Rows:** T1, T2, T3, T4, T5, T6
**Classification:** architectural; design below, approved with the milestone plan (2026-12-24)

## Task status

- [x] Task 1 — named trailers in doc-drift
- [ ] Task 2 — docs, the skill, and this repo turns the setting on

## Definition of Done

Copied from the ledger:

- [ ] `Docs-Not-Affected: <doc>: <reason>` satisfies only the mappings for
      that doc
- [ ] A setting, off by default, requires every trailer to name a doc. With
      it on, an unnamed trailer satisfies nothing, and the error shows how
      to name one and says that a new commit in the range is enough.
- [ ] With the setting off, an unnamed trailer behaves as it does in 0.19.0
- [ ] A trailer naming a doc that no mapping has is an error with the
      setting on, and a warning with it off
- [ ] The output lists which mapping each trailer satisfied
- [ ] The checks and configuration references, the drift map's header and
      the `doc-anti-drift` skill describe the named form
- [ ] This repository turns the setting on

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `emit-fresh` | `jk-standards emit all --check` |
| `discipline` | `jk-standards all` (plus `--base origin/main`) |
| `gate` | `scripts/verify.sh` |

## Design

- A trailer's value is split at its first `: `. When the text before it is
  the `doc` of a mapping, the trailer is **named**. When it only looks like
  a path (no whitespace, and it contains `/` or ends in `.md` or `.mdx`) it
  names an **unmapped** doc. Otherwise the trailer is **unnamed**. A named
  trailer needs a non-empty reason, and one with none excuses nothing.
- Setting: `doc_drift.require_named_trailers`, a boolean, default false. A
  non-boolean is a `ConfigError`.
- Setting off: named excuses its doc; unnamed excuses everything, as in
  0.19.0; unmapped gives a warning and counts as unnamed.
- Setting on: named excuses its doc; unnamed excuses nothing; unmapped is an
  error.
- For each triggered mapping the output says what satisfied it: the doc was
  changed, or which trailer excused it.
- The finding's advice shows the named form for that doc and says a new
  commit in the range is enough.

## Task 1 — named trailers in doc-drift

**Files:** `src/jk_standards/checks/doc_drift.py`,
`src/jk_standards/config.py`, `tests/test_doc_drift.py`,
`tests/test_config.py`, `docs/checks.md`, `docs/configuration.md` and their
site mirrors, `CHANGELOG.md`.

1. Write the failing tests: the issue's two-mapping case with a named
   trailer; the setting on with an unnamed trailer; an old unnamed trailer
   plus a new named one; an unmapped name with the setting on and off; a
   named trailer with no reason; the per-mapping output; a reason that
   contains a colon but no path stays unnamed.
2. Run them and see them fail, implement, run to green.
3. Update the references and CHANGELOG, including that a trailer already
   starting with a mapped path narrows with the setting off. Re-emit and
   run the validation set.

## Task 2 — docs, the skill, and this repo turns the setting on

**Files:** `skills/doc-anti-drift/SKILL.md`, `.github/docs-drift-map.yml`,
`jk-standards.yaml`, the site how-to and quickstart pages that show the
trailer, `README.md` where it shows it.

1. Set `require_named_trailers: true` in `jk-standards.yaml` and run
   `jk-standards doc-drift --base origin/main`.
2. Update every place that shows the trailer to the named form.
3. Run the validation set, tick the DoD, close the rows, append evidence.
