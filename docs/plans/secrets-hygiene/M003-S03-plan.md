---
class: plan
---

# M003/S03 plan — `jk-standards secrets audit`

Status: current (2026-12-24)

**Slice:** M003/S03, in `docs/plans/secrets-hygiene/ledger.md`
**Rows:** R11
**Classification:** architectural; design in this plan and `M003-decisions.md` (2026-12-16)

## Task status

- [x] Task 1 — discovery and the `gh` metadata adapter
- [x] Task 2 — the audit engine: stale, missing, unmanaged, orphaned
- [x] Task 3 — the `secrets audit` CLI verb and its docs
- [ ] Task 4 — the live run over `~/dev`

## Definition of Done

Copied from the ledger:

- [x] `audit` discovers the git repos with GitHub remotes cloned under the
      repos root (the discovery `rotate --all` reuses), reads each repo's
      declarations, and lists secret names, stores and `updated_at`
      through `gh`
- [x] It reports stale, missing, unmanaged and orphaned secrets and exits
      0, 1 or 2
- [x] Tests run against a fake `gh` adapter, and no code path reads a
      secret value
- [ ] A real run over the operator's repos root reproduces the 2026-12-07
      inventory and flags the stale Anthropic keys in `agentic-java-demo`
      and `DrumGenerator` (output recorded)

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `discipline` | `jk-standards all` (plus `--base main`) |
| `gate` | `scripts/verify.sh` |
| `live` | `jk-standards secrets audit` over `~/dev`; the summary and flagged lines go in `evidence/M003-S03.md` (decision 2026-12-16) |

## Task 1 — discovery and the `gh` metadata adapter

**Files:** create `src/jk_standards/secrets_hygiene/discovery.py`,
`src/jk_standards/secrets_hygiene/gh.py` and `tests/test_secrets_audit.py`.

Steps:

1. Write the failing tests first.
   - **Discovery** runs over a temporary root with these immediate
     children:
     - a repo with a github.com origin, both
       `https://github.com/o/r.git` and `git@github.com:o/r.git`;
     - a worktree (a `.git` file) of the same `o/r`;
     - a repo owned by another owner;
     - a non-git directory;
     - a non-GitHub remote.

     It must yield one `Checkout(slug="o/r", path=<the repo, not the worktree>)`
     and skip the rest. A worktree-only slug is kept, using the worktree
     path. The origin URL is read with `git -C <dir> remote get-url origin`
     through `gitutil`'s runner style.
   - **The adapter.** `GhCli.list_secrets(slug, store)` builds exactly
     `["gh", "secret", "list", "-R", slug, "--json", "name,updatedAt"]`,
     adding `"--app", "dependabot"` for that store, and parses the JSON
     into `SecretMeta(name, updated_at: datetime)`. A non-zero exit raises
     `GhError` carrying stderr's first line. `GhCli.is_archived(slug)`
     uses `gh api repos/<slug> --jq .archived`, and `GhCli.login()` uses
     `gh api user --jq .login`. A recorded-runner test asserts that every
     argv the adapter can build starts with `gh secret list`, `gh api user`
     or `gh api repos/`. No `secret set` or `secret get` path exists.
2. Run the tests and see them fail.
3. Implement both modules. The adapter takes an injectable
   `runner(argv) -> CompletedProcess`, and the tests pass a fake runner.
   A `FakeGh` class in the test module serves the engine tests.
4. Run the tests to green, re-emit `doc-coverage.json`, then the validation
   set.

## Task 2 — the audit engine

**Files:** create `src/jk_standards/secrets_hygiene/audit.py` and extend
`tests/test_secrets_audit.py`.

The engine computes `audit(checkouts, manifest, gh, now) -> AuditResult`,
with findings defined as:

- **stale:** a secret present in a store whose age (`now - updated_at`) is
  above its maximum. The maximum is the repo's declared `max_age_days`;
  for an undeclared secret it is the manifest's `default_max_age_days`.
  `null` never goes stale.
- **missing:** declared for a store but absent from it.
- **unmanaged:** present in a store but either not declared by the repo
  (the detail reads `undeclared`), or declared with no matching manifest
  entry (the detail reads `no manifest entry`). A repo with no `secrets:`
  section treats everything present as undeclared.
- **orphaned:** a manifest entry that matches no secret present in, or
  declared by, any discovered repo.

Other outcomes:

- An archived repo is skipped and noted.
- A repo `gh` cannot read is noted, and marks the result incomplete.
- A repo whose `jk-standards.yaml` fails to load is noted, and also marks
  the result incomplete.
- A manifest ambiguity is a `ManifestError`, raised before any `gh` call.

The result also carries an inventory (repo, store, name, `updated_at`, age
in days) for the listing.

Steps:

1. Write the failing tests first. Use a fixed `now`, a `FakeGh` and
   checkouts with written `jk-standards.yaml` files. Cover:
   - each finding type alone;
   - the declared maximum overriding the default;
   - the `null` maximum;
   - a scoped manifest entry versus an unscoped one;
   - an orphaned entry;
   - an archived repo skipped;
   - an unreadable repo making the result incomplete;
   - the exit mapping: clean 0, findings 1, incomplete 2. Incomplete wins
     over findings.
2. Run the tests and see them fail, implement the engine, and run them to
   green. Then re-emit and run the validation set.

## Task 3 — the `secrets audit` CLI verb and its docs

**Files:**
- `src/jk_standards/cli.py` (a `secrets` verb through
  `_extract_verb_argv`, handing off to `secrets_hygiene.cli.main`)
- create `src/jk_standards/secrets_hygiene/cli.py`
- `tests/test_secrets_audit.py`
- `docs/configuration.md` and `configuration.mdx` (the CLI section)
- `docs/secrets-standard.md` ("What the toolkit enforces": `audit`)
- `ARCHITECTURE.md`, if the component map lists CLI verbs
- `README.md`, where it lists verbs
- `CHANGELOG.md`

The usage line:

```
jk-standards secrets audit [--manifest PATH] [--repos-root DIR] [--owner LOGIN] [--json]
```

- The repos root comes from the flag, else the manifest. With neither,
  `audit` exits 2 with a message.
- The owner comes from the flag, else the manifest, else `gh api user`.
- Text output lists the inventory as `repo  store  NAME  updated  age`,
  then the findings, then a summary of counts. `--json` emits the same
  data as one object.
- A missing or unauthenticated `gh` exits 2.

Steps:

1. Write the failing CLI tests (through `main([...])` with the adapter and
   discovery monkeypatched):
   - the exit codes 0, 1 and 2;
   - a missing repos root gives 2;
   - `--json` parses;
   - a manifest error gives 2;
   - an output-value scan: every printed line comes from names, stores,
     dates and finding labels. The fake's secret names include a sentinel,
     and nothing else is ever printed.
2. Implement the verb and the docs. Run the validation set, including
   `jk-standards all --base main`.

## Task 4 — the live run

1. Run `jk-standards secrets audit --repos-root ~/dev --json` and the text
   form locally. Keep the full output outside the repo, in the session
   scratchpad.
2. Reconcile against the 2026-12-07 inventory (12 repo secrets across 5
   repos) adjusted for M002, which deleted both of jk-standards' secrets
   from both stores (`evidence/M002-S03.md`). Explain any remaining
   difference from the live `gh` data, not from assumption.
3. Confirm stale findings for `ANTHROPIC_API_KEY` in
   `JimAKennedy/agentic-java-demo` and `JimAKennedy/DrumGenerator`.
4. Record in `evidence/M003-S03.md`:
   - the command;
   - the exit code;
   - the counts per finding type and per repo;
   - the reconciliation;
   - those two stale lines, verbatim.

   Do not record the full inventory (decision 2026-12-16).
5. Tick the DoD boxes, set the slice to `done`, and append the evidence.
