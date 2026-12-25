---
class: plan
---

# M001 report — No silent passes

Status: current (2026-12-24)

Review record for milestone M001 of `docs/plans/silent-passes/ledger.md`,
generated at the `/jk:auto` review gate. The next step is a human reading
this and choosing `/jk:ship`.

**Vision:** A check never reports success for something it did not look at, and the delivery workflow never starts work that is waiting for something else. Where a check is told to excuse or skip something, its output says what.

**Branch:** `milestone/M001-silent-passes`, not pushed.

## Look at these twice

- **Two changes can turn a consumer's build red on upgrade.** A `doc_roots`
  entry that does not exist is now a config error. Git does not keep empty
  directories, so a root filled only by a build fails in a fresh checkout.
  And with the named-trailer setting off, a trailer that already starts with
  a mapped doc's path and a colon now excuses that doc alone. The changelog
  states both.
- **A mistyped doc name in a trailer needs a reword.** With the setting on,
  which it now is here, that is an error a new commit cannot clear. This is
  as agreed, but it is the one case where history must be edited.
- **The `/jk:*` rule for waiting slices is wording.** A test proves each
  command file names the key. Nothing tests that a model obeys it.
- **The paid skill evals have not run on this branch.** They run in CI on
  the pull request.
- **The vendored `.claude/skills` are unchanged.** This repo's own sessions
  follow the new skill text only after a release and a lock update.
  (Corrected after the release: this first said the same of
  `.claude/commands/jk`, which is a link to `commands/` and so was always
  current.)
- **Corrections made during the run:** `doc-drift` could not see S01's first
  commit until after it was made; `docs/skills.md` first got only a date
  bump; a shared parser briefly dropped `.mdx` from two defaults and was
  caught before its commit. The evidence files record each.

## Slices

| Slice | Title | Rows | Status |
|---|---|---|---|
| M001/S01 | Generated docs that share a generator | G1, G2, G3, G4 | done |
| M001/S02 | Doc roots that are files, or missing | D1, D2, D3, D4, D5 | done |
| M001/S03 | Trailers that name the doc they excuse | T1, T2, T3, T4, T5, T6 | done |
| M001/S04 | Slices that wait for something outside the ledger | W1, W2, W3, W4 | done |

## Definition of done

- [x] (M001/S01) With two docs written by one command, drift in either one is reported, whichever is listed first
- [x] (M001/S01) Every configured doc has its original content after the check, whether the check passes, finds drift or a generator fails
- [x] (M001/S01) Each distinct command runs once per check
- [x] (M001/S01) The module docstring and the checks reference describe what is restored: the configured docs, not other files a generator writes
- [x] (M001/S02) A `doc_roots` entry that names a file governs that one doc
- [x] (M001/S02) A configured root that does not exist is a config error (exit 2) that names the entry. The built-in default root, which nobody wrote, never causes one.
- [x] (M001/S02) A root entry may carry `class:`, and every check that reads a doc's class honours it, so a README needs no front matter
- [x] (M001/S02) The `snippet_regions` and `research_provenance` doc roots follow the same rules
- [x] (M001/S02) The configuration references and the CHANGELOG cover all of this, and the CHANGELOG says that a missing root now fails
- [x] (M001/S03) `Docs-Not-Affected: <doc>: <reason>` satisfies only the mappings for that doc
- [x] (M001/S03) A setting, off by default, requires every trailer to name a doc. With it on, an unnamed trailer satisfies nothing, and the error shows how to name one and says that a new commit in the range is enough.
- [x] (M001/S03) With the setting off, an unnamed trailer behaves as it does in 0.19.0
- [x] (M001/S03) A trailer naming a doc that no mapping has is an error with the setting on, and a warning with it off
- [x] (M001/S03) The output lists which mapping each trailer satisfied
- [x] (M001/S03) The checks and configuration references, the drift map's header and the `doc-anti-drift` skill describe the named form
- [x] (M001/S03) This repository turns the setting on
- [x] (M001/S04) The `ledger` check accepts `**Waits for:**` on a slice as prose, and refuses it empty
- [x] (M001/S04) `/jk:next`, `/jk:plan` and `/jk:auto` do not start a slice that has one. They name what it waits for and take the next ready slice, and stop only when none is ready.
- [x] (M001/S04) `/jk:status` and `/jk:close` do not present a waiting slice as ready
- [x] (M001/S04) A person records arrival by renaming the key to `**Waited for:**` and adding what satisfied it. The check refuses that key empty, and refuses a `done` slice that still has `Waits for`.
- [x] (M001/S04) The ledger standard defines both keys, and `/jk:assess` says when to write one

## Validation

Run on the change that became the last implementation commit:

| Token | Result |
|---|---|
| `format` | exit 0 |
| `unit` | exit 0; 840 passed, 1 skipped (the optional C++ grammar; its 30 tests passed separately with the grammar installed) |
| `emit-fresh` | exit 0 |
| `discipline` | exit 0, and exit 0 again with `--base origin/main` after the commit |
| `gate` | every `scripts/verify.sh` step exit 0, run in parallel rather than through the script |

The reproductions used to assess #153, #154 and #155 were rerun on fresh
copies: drift in the second doc of a shared command is reported and the doc
is restored; a missing root exits 2, for `snippet-regions` too; a trailer
naming one doc leaves the other mapping failing.

## Traceability

- `298f551` plan: M001 slice plans and decisions (silent-passes) — Slice: M001/S01
- `fb41011` fix: generated-freshness sees drift in every doc a shared generator writes (M001/S01) — Slice: M001/S01, Rows: G1, G2, G3, G4
- `4be4e0d` fix: doc roots may be files, and a missing one is a config error (M001/S02) — Slice: M001/S02, Rows: D1, D2, D4
- `6c16cbd` feat: a doc root that is one file may state its class (M001/S02) — Slice: M001/S02, Rows: D3, D5
- `54a6254` feat: a Docs-Not-Affected trailer can name the doc it excuses (M001/S03) — Slice: M001/S03, Rows: T1, T2, T3, T4, T5
- `89ce449` docs: teach the named trailer, and require it in this repo (M001/S03) — Slice: M001/S03, Rows: T6
- `0d237de` feat: a slice can wait for something outside the ledger (M001/S04) — Slice: M001/S04, Rows: W1, W3
- `b140e30` feat: the /jk commands pass over a slice that waits (M001/S04) — Slice: M001/S04, Rows: W2, W4
- the commit that adds this report — Slice: M001/S04
- the commit that marks the milestone `done` in the ledger — Slice: M001/S04
- after review: the commit that treats a comment left open on a `Waits for`
  line as empty, fixing CodeQL alert 9 on PR #159 — Slice: M001/S04, Rows:
  W1, W3

Untraced commits: none.

## Decisions

From `M001-decisions.md`:

### 2026-12-24 — planning M001/S01 to S04

- **Q (S04):** when a slice waits for something outside, do the commands
  stop, or pass over it? — **A:** pass over it, like an unmet `Depends`:
  name what it waits for, take the next ready slice, and stop only if none
  is ready. This changed one definition-of-done line from the assessed
  ledger.
- **Q (S03):** should this repository turn on the named-trailer setting? —
  **A:** yes. It stays off by default for everyone else.
- **Q:** approve the designs in the four plans, so the run can execute
  unattended? — **A:** approved.
- **Decision (S01):** each distinct command runs once, and every configured
  doc is restored after each one, including after an interrupt. A doc that
  was missing is removed again. — **Why:** the check promises an untouched
  tree.
- **Decision (S02):** a missing root is an error when a check walks the
  roots, not when the config loads. — **Why:** `secrets audit` loads other
  repos' configs, and a bad doc root must not hide their secrets.
- **Decision (S02):** `class:` is allowed on file roots only, and front
  matter that disagrees fails `doc-taxonomy`. — **Why:** a class on a
  directory would classify docs nobody looked at.
- **Decision (S02):** a file root that git does not track is still skipped,
  but the output says so. — **Why:** a named file that is silently not
  checked is this milestone's own subject.
- **Decision (S03):** one doc per trailer. With the setting off, a trailer
  that already starts with a mapped doc's path now excuses only that doc.
  — **Why:** that is what it says. The changelog states it.

### 2026-12-24 — executing M001/S02

- **Decision (judgment call, Task 1):** a doc reached through two roots is
  listed once, and a file root is not filtered by `exempt_dirs`. — **Why:**
  naming a file outright is more specific than exempting its directory, and
  a double listing would report each finding twice.
- **Decision (judgment call, Task 2):** `class:` is refused in the
  `doc_roots` lists of `snippet_regions` and `research_provenance`. —
  **Why:** the class belongs to the doc, not to one check, and ignoring the
  key there would be another silent pass.

### 2026-12-24 — executing M001/S03

- **Decision (judgment call, Task 1):** a trailer that names an unmapped doc
  is an error with the setting on, as agreed, and its message says to reword
  that commit. — **Why:** unlike an unnamed trailer, it cannot be fixed by a
  new commit, because the mistyped one stays in the range.
- **Decision (judgment call, Task 1):** a value counts as naming a path only
  when a colon follows it. — **Why:** `n/a` and similar are reasons, however
  poor, not mistyped paths.

### 2026-12-24 — executing M001/S04

- **Decision (judgment call, Task 2):** the waiting rule also covers an
  `in-progress` slice that gains `Waits for`, and `/jk:auto` halts without a
  report when only waiting slices are left. — **Why:** the agreed rule is that
  a waiting slice is not worked on, and a milestone with one left is not
  finished.
