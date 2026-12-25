---
class: plan
---

# M001 decisions

Status: current (2026-12-24)

Every question asked, its answer, and every choice made on the user's
behalf while planning and executing M001 (silent passes). Append-only.

## 2026-12-24 — planning M001/S01 to S04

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

## 2026-12-24 — executing M001/S02

- **Decision (judgment call, Task 1):** a doc reached through two roots is
  listed once, and a file root is not filtered by `exempt_dirs`. — **Why:**
  naming a file outright is more specific than exempting its directory, and
  a double listing would report each finding twice.
- **Decision (judgment call, Task 2):** `class:` is refused in the
  `doc_roots` lists of `snippet_regions` and `research_provenance`. —
  **Why:** the class belongs to the doc, not to one check, and ignoring the
  key there would be another silent pass.

## 2026-12-24 — executing M001/S03

- **Decision (judgment call, Task 1):** a trailer that names an unmapped doc
  is an error with the setting on, as agreed, and its message says to reword
  that commit. — **Why:** unlike an unnamed trailer, it cannot be fixed by a
  new commit, because the mistyped one stays in the range.
- **Decision (judgment call, Task 1):** a value counts as naming a path only
  when a colon follows it. — **Why:** `n/a` and similar are reasons, however
  poor, not mistyped paths.

## 2026-12-24 — executing M001/S04

- **Decision (judgment call, Task 2):** the waiting rule also covers an
  `in-progress` slice that gains `Waits for`, and `/jk:auto` halts without a
  report when only waiting slices are left. — **Why:** the agreed rule is that
  a waiting slice is not worked on, and a milestone with one left is not
  finished.
