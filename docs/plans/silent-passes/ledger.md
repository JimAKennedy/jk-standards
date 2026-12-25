---
class: gated
---

# Silent Passes Ledger

Status: current (2026-12-24)

**Source:** GitHub issues #153, #154, #155 and #156, all raised on
2026-12-24 against 0.19.0. Each was confirmed on `main` at assess time:
#153, #154 and #155 by running them, #156 from `_check_depends`. Every
behaviour the issues ask for is exactly one row. The rows marked "assess"
were added here.

## Milestone M001 — No silent passes

**Vision:** A check never reports success for something it did not look at,
and the delivery workflow never starts work that is waiting for something
else. Where a check is told to excuse or skip something, its output says
what.
**Branch:** milestone/M001-silent-passes
**Status:** in-progress

### Slice M001/S01 — Generated docs that share a generator

**Plan:** M001-S01-plan.md
**Validation:** format, unit, discipline, gate
**Evidence:** evidence/M001-S01.md
**Status:** done

**Definition of Done**

- [x] With two docs written by one command, drift in either one is
      reported, whichever is listed first
- [x] Every configured doc has its original content after the check,
      whether the check passes, finds drift or a generator fails
- [x] Each distinct command runs once per check
- [x] The module docstring and the checks reference describe what is
      restored: the configured docs, not other files a generator writes

| ID | Issue | Item | Lands in | Verification | Status |
|---|---|---|---|---|---|
| G1 | #153 | Drift in a second doc sharing a generator passes unreported, because its snapshot is taken after the first entry regenerated it | `src/jk_standards/checks/generated_freshness.py` | pytest case with two docs on one command, each stale in turn | `done` |
| G2 | #153 | The check leaves the working tree modified; all configured docs are snapshotted before any command and restored after each, including on failure | `src/jk_standards/checks/generated_freshness.py` | pytest cases comparing file bytes before and after the pass, drift and generator-failure paths | `done` |
| G3 | #153 | Entries that share a command run it once | `src/jk_standards/checks/generated_freshness.py` | pytest case counting generator runs | `done` |
| G4 | assess | The docs state the restore guarantee and its limit | `docs/checks.md`, `site/src/content/docs/reference/checks.mdx` | `doc-drift` green over the change | `done` |

### Slice M001/S02 — Doc roots that are files, or missing

**Plan:** M001-S02-plan.md
**Validation:** format, unit, emit-fresh, discipline, gate
**Evidence:** evidence/M001-S02.md
**Status:** done

**Definition of Done**

- [x] A `doc_roots` entry that names a file governs that one doc
- [x] A configured root that does not exist is a config error (exit 2) that
      names the entry. The built-in default root, which nobody wrote, never
      causes one.
- [x] A root entry may carry `class:`, and every check that reads a doc's
      class honours it, so a README needs no front matter
- [x] The `snippet_regions` and `research_provenance` doc roots follow the
      same rules
- [x] The configuration references and the CHANGELOG cover all of this, and
      the CHANGELOG says that a missing root now fails

| ID | Issue | Item | Lands in | Verification | Status |
|---|---|---|---|---|---|
| D1 | #155 | A root that is a file is a root of that one document | `src/jk_standards/config.py` | pytest case: a `README.md` root with no class fails `doc-taxonomy` | `done` |
| D2 | #155 | A configured root that does not exist is a config error | `src/jk_standards/config.py` | pytest cases for the exit code, the named entry and the exempt default | `done` |
| D3 | #155 | A root entry can state its doc's class. Front matter that disagrees with it is reported rather than one silently winning. | `src/jk_standards/config.py`, `src/jk_standards/frontmatter.py`, the checks that call `read_class` | pytest cases for `doc-taxonomy`, `status-prose`, `count-drift`, `doc-completeness` and `research-provenance` | `done` |
| D4 | assess | `snippet-regions` and `research-provenance` walk their own roots with the same silent skip. Confirmed for `snippet-regions`: a dangling reference in a `README.md` root passes and the same file under `docs/` fails. | `src/jk_standards/checks/snippet_regions.py`, `src/jk_standards/checks/research_provenance.py` | pytest cases for a file root and a missing root in each | `done` |
| D5 | assess | Docs, config schema and changelog, with the upgrade effect stated | `docs/configuration.md`, `site/`, `CHANGELOG.md` | `doc-drift` and `emit-fresh` green | `done` |

### Slice M001/S03 — Trailers that name the doc they excuse

**Plan:** M001-S03-plan.md
**Validation:** format, unit, emit-fresh, discipline, gate
**Evidence:** evidence/M001-S03.md
**Status:** in-progress

**Definition of Done**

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

| ID | Issue | Item | Lands in | Verification | Status |
|---|---|---|---|---|---|
| T1 | #154 | A trailer can name its doc, and then excuses only that doc's mappings | `src/jk_standards/checks/doc_drift.py` | pytest case from the issue: two mappings, one named trailer, the other mapping fails | `open` |
| T2 | #154 | A setting that requires named trailers, off by default | `src/jk_standards/config.py`, `src/jk_standards/checks/doc_drift.py` | pytest cases with the setting on and off | `open` |
| T3 | #154 | A trailer that names an unmapped doc is reported, so a typo is not an excuse | `src/jk_standards/checks/doc_drift.py` | pytest cases for the error and the warning | `open` |
| T4 | #154 | The summary lists the mapping each trailer satisfied | `src/jk_standards/checks/doc_drift.py` | pytest case over the output | `open` |
| T5 | #154 | Trailers already in the range when the setting is turned on: an unnamed one satisfies nothing, and a named trailer on a new commit fixes it without rewriting history | `src/jk_standards/checks/doc_drift.py`, `docs/checks.md` | pytest case: an old unnamed trailer plus a new named one passes | `open` |
| T6 | assess | Docs, skill and changelog for the named form and the setting | `docs/`, `site/`, `skills/doc-anti-drift/SKILL.md`, `.github/docs-drift-map.yml`, `CHANGELOG.md` | `doc-drift` and `emit-fresh` green; `skill-lint` green | `open` |

### Slice M001/S04 — Slices that wait for something outside the ledger

**Plan:** M001-S04-plan.md
**Validation:** format, unit, discipline, gate
**Evidence:** evidence/M001-S04.md
**Status:** open

**Definition of Done**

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

| ID | Issue | Item | Lands in | Verification | Status |
|---|---|---|---|---|---|
| W1 | #156 | The check accepts `Waits for` as prose and refuses it empty | `src/jk_standards/checks/ledger.py` | pytest cases for the accepted and empty forms | `open` |
| W2 | #156 | The commands do not start a waiting slice; they name what it waits for, and stop when no other slice is ready | `commands/next.md`, `commands/plan.md`, `commands/auto.md`, `commands/status.md`, `commands/close.md` | pytest case that each command file names the key | `open` |
| W3 | #156 | Arrival is recorded by a person, as `Waited for` with what satisfied it | `src/jk_standards/checks/ledger.py`, `docs/ledger-standard.md` | pytest cases for `Waited for`, and for a `done` slice that still waits | `open` |
| W4 | assess | The standard, the checks references, `/jk:assess` and the changelog cover both keys | `docs/ledger-standard.md`, `docs/checks.md`, `site/`, `commands/assess.md`, `CHANGELOG.md` | `doc-drift` green | `open` |

## Sequencing

- No slice depends on another. S01 and S02 come first because they are
  bugs, and S03 and S04 are requests.
- **Order against secrets-hygiene:** this milestone lands before
  secrets-hygiene M004, which has not started. M004's branch is cut again
  from `main` after this one merges.
- **Evals:** S03 edits a skill and S04 edits the commands, so the
  milestone's PR runs the paid eval gate in CI. No slice owes the `eval`
  token, because no local credential exists since secrets-hygiene M002.
- **Vendored copies:** `.claude/commands/jk` and `.claude/skills` are
  installed from a release. They pick up these changes when the lock moves
  to the release that carries them, not in this milestone.

## Decisions adopted at assess

All agreed on 2026-12-24.

- **A missing root is an error, not a warning.** An upgrade can turn a
  consumer's build red, but only where docs are already going unchecked.
- **The named-trailer setting is off by default, and a trailer naming an
  unmapped doc is then only a warning.** Trailers of the form
  `path: reason` may already exist, and must not start failing.
- **Waiting is prose.** The check cannot verify an outside event, so the
  aim is that the workflow does not start the slice and a person decides.
- **A waiting slice is passed over, not a full stop.** Agreed when the
  milestone was planned: like an unmet `Depends`, it does not hold up later
  slices that are ready. See `M001-decisions.md`.

## Out of scope

- **#96** (untracked docs are skipped without disclosure) is related, but
  was raised earlier and is not part of this milestone.
- **A release.** Merging closes the four issues. Consuming repos get the
  fixes at the next release, which secrets-hygiene M005 plans.
