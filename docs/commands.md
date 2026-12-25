---
class: gated
---

# Workflow commands index

Status: current (2026-12-24)

Slash commands shipped by this repo, under `commands/<name>.md`, vendored into
a consuming project with `jk-standards install-commands`. They are the
procedural half of the discipline: the skills teach an agent how to write
within the conventions, the checks enforce them, and these commands drive the
delivery loop that produces the work in the first place.

Commands install to `.claude/commands/jk` by default. A project command in a
subdirectory is namespaced by it, so a vendored command is invoked as
`/jk:<name>` and never claims a bare name a consuming repo may want for itself.

| Command | Does |
|---|---|
| assess | Reads a free-form input document — an audit, a product vision, a feature brief — or a structured spec change directory (OpenSpec's `openspec/changes/<id>/` is the worked example; its task checklist is excluded as the mirror-to-be), reconciles every item against the codebase, refines the decomposition with the user section by section, and writes a conforming ledger whose `Source:` names the input and whose rows cite spec requirements rather than restate them. Given a free-form proposal in a repo running a spec system, it materializes the change through that system's own workflow first — and prints install guidance when the system is absent. Every input item becomes exactly one row, including the ones deliberately not actioned |
| plan | Takes the next open slice, classifies the work, writes an implementation plan beside the ledger carrying a task-status checklist and the slice's definition of done copied verbatim, self-reviews it for coverage and placeholders, and registers the plan path on the slice. When the ledger's `Source:` names a spec document, the plan cites the requirements its slice implements by name and never paraphrases them. Also repairs an existing plan when execution proves a step wrong, without resetting the boxes of tasks that already landed |
| auto | Drives one milestone end to end by composing the commands below: derives its position from the ledger, front-loads every clarifying question and records the answers in a per-milestone `decisions.md`, plans and executes slice after slice without stopping at boundaries, halts rather than guesses on anything a human must decide, notes at orient time when the ledger's `Source:` spec system lacks its CLI (install pointer, never a blocker), and ends at a review gate — a generated `report.md` of every change, validation, and decision — leaving `/jk:ship` as a deliberate act taken after reading it. Fully re-entrant: an interrupted or freshly-invoked run recomputes everything from the files, so the call after `/jk:close` picks up the next milestone |
| next | Executes exactly one task — the first unchecked box in the plan's task-status checklist: derives its position from the files, works the task test-first, runs the slice's full validation set, appends the evidence, and commits code, checkbox, ledger row and evidence as one unit with traceability trailers (the evidence names no commit SHA: it ships inside the commit it would name, so the trailers are the join) — then stops at the slice boundary. Stops and asks rather than guessing when the milestone's branch does not exist and the ledger is not on the default branch |
| ship | Refuses to ship an unfinished milestone, rebases onto the default branch when the base has moved (re-running the gates on the rebased head; conflicts stop the run), syncs the changelog and roadmap, pushes, opens a pull request whose body is generated from the ledger and from git trailers rather than written from memory, then watches the checks and merges on green — the human review gate sits before this command, in the milestone report — prompting for `/jk:close` afterwards. On a whole-milestone run the docs sync also sets the milestone's `Status: done`, made true by the merge itself, so `/jk:close` verifies rather than commits; a `--slice` run never touches the milestone's status. A failed check or a requested change stops the run rather than being fixed in place. When the ledger's `Source:` document carries a task checklist, the docs-sync commit ticks it exactly as far as the ledger proves — the mirror rule — and the PR body links the spec change |
| close | Verifies the merge landed and that the milestone already reads `done` on the default branch — `/jk:ship` sets the status in its pre-PR docs sync, so this command commits nothing and a protected default branch never needs a second pull request. A ledger that disagrees with the tree is reported as a finding, never tidied. Deletes the branch, cuts or rebases the next milestone's branch on the genuinely current base, and prints the next action. Verifies a mirror checklist against the ledger's proof (an unprovable tick is a finding at any close; a short mirror only at the final milestone's), and at the final close names the spec system's archival step as the user's next action |
| status | Reads a delivery ledger and reports milestone/slice state, the next actionable slice, and any disagreement between the ledger and the working tree. Read-only: it never writes a file, and reports anything that would change state as something for the user to run |
| sdlc-retro | Runs one cycle of the periodic portfolio retrospective: locates the installed `sdlc-retro` skill and its bundled collector (refusing rather than improvising one), banks an incremental evidence snapshot with `--since auto`, interprets it against the previous snapshot in the skill's prescribed order, and updates the standing report per the ledger README's report brief. Commits what the run changed in tracked files; the snapshot itself is committed only where the brief says the ledger is tracked (public repos normally gitignore it as private telemetry). Unlike the delivery-loop commands above it operates on a portfolio of repos, not a ledger |

A slice that carries `Waits for` is waiting for something outside the ledger.
`auto`, `next` and `plan` pass over it and name what it waits for, `status` and
`close` never present it as ready, and `assess` says when to write one. None of
them removes the key: a person does, by renaming it to `Waited for`.

The commands operate on the ledger format defined in the
[ledger standard](ledger-standard.md) and gated by the `ledger` check. A
command may assume a conforming ledger, because the check is what guarantees
one.

## The loop

```
research (free-form, outside this workflow)
  └─ /jk:assess <doc>     → ledger.md
       └─ /jk:plan        → <slice>-plan.md, slice in-progress
            └─ /jk:next   → one task, validated, evidenced, committed  ⟲
                 └─ /jk:ship   → PR, traced back to the ledger
                      └─ /jk:close  → merged, branch retired, next milestone ready
```

`/jk:status` reads at any point in that loop and changes nothing.

Three properties hold throughout, and are what the commands exist to protect:

**State lives in files.** The ledger, the plan's checkboxes, the evidence
files, and git. No command carries state in its head between invocations —
each derives its position by re-reading. An interrupted session loses nothing
and resumes by running the same command again.

**Nothing claims completion without evidence.** A slice reaches `done` only
with its definition of done checked, its validation tokens run, and an evidence
file recording what those runs returned. `/jk:ship` re-runs the whole set on
the current head rather than trusting that it passed when the slice landed.

**Every change traces to the plan.** Commits carry `Plan`, `Slice` and `Rows`
trailers, so the join between the tree and the ledger is a `git log --grep`
away in both directions. `/jk:ship` builds its pull-request body from those
trailers, and lists any commit that carries none as untraced work rather than
omitting it.

Commands lean on the [Superpowers](https://github.com/obra/superpowers) skills
where they are installed — `brainstorming` for refinement, `writing-plans` for
decomposition, `subagent-driven-development` for execution,
`verification-before-completion` for the gate — and each names the equivalent
by hand so a project without them still gets the same discipline.

## Consuming

Add a `commands` block to the same `skills-lock.json` that pins vendored
skills:

```json
{
  "version": 1,
  "jkStandardsVersion": "<the release this lock is pinned against>",
  "commands": {
    "status": {
      "source": "JimAKennedy/jk-standards",
      "sourceType": "github",
      "commandPath": "commands/status.md",
      "computedHash": "<sha256 of the command file>"
    }
  }
}
```

Commands are pinned by the same `jkStandardsVersion` as skills, and fetched
from the tag it names. An entry may override that with its own `ref` — the
escape hatch for an asset vendored from a repo this version says nothing
about.

Then install, and verify the pinned hashes on demand:

```bash
jk-standards install-commands
jk-standards install-commands --check
```

One lock file, one hash discipline, two kinds of vendored asset.
