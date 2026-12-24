---
class: plan
---

# M003 decisions

Status: current (2026-12-24)

Append-only record of every question, answer, and choice made on the user's
behalf while planning and executing M003 (secrets-hygiene: the secrets
standard, readable and checkable), per `/jk:auto`.

## 2026-12-16 — planning M003/S01, S02, S03

Facts gathered before asking:

- `~/dev` holds 15 git checkouts. Three are worktrees (`poly-ci-macos15` and
  `poly-pr401` of `poly`, `DrumPostProcessor-lcovfix` of
  `DrumPostProcessor`), and `microservices-demo`'s origin is
  `GoogleCloudPlatform/microservices-demo`. Discovery must dedupe by remote
  and filter by owner.
- `gh secret list` (metadata only): `agentic-java-demo`'s
  `ANTHROPIC_API_KEY` is dated 2025-12-17 and `DrumGenerator`'s 2026-01-01.
  Neither repo has a Dependabot secret.
- The repo is public.

Questions:

- **Q:** M003/S03 records a real `secrets audit` run in
  `evidence/M003-S03.md`, but this repo is public and the vision calls the
  cross-repo inventory operator-private. What goes in the committed
  evidence? — **A:** summary plus flagged lines: the command, the exit
  code, counts per finding type and per repo, and the verbatim lines for the
  stale Anthropic keys in `agentic-java-demo` and `DrumGenerator`. The full
  output stays local.
- **Q:** when the same secret name holds different values in different
  repos, how does the operator manifest link them? — **A:** each entry has
  an `id`, a `name` (defaulting to the id), a keychain reference, optional
  check and mint providers, and an optional `repos:` list. One shared value
  is one unscoped entry. Different values are separate entries scoped by
  `repos:`. Two entries matching one repo and name is a config error.

Choices made on the user's behalf (each one proposed in the plans, and
correctable at the design approval):

- **Decision:** S01, S02 and S03 are **architectural**: they define two
  file formats, a check and a CLI verb. Their designs are the plans
  themselves, approved together before execution. — **Why:** `/jk:auto`
  front-loads `/jk:plan`'s design gate.
- **Decision:** the declaration is a top-level `secrets:` list in
  `jk-standards.yaml`, with each entry holding `name`, `stores` (from
  `actions` and `dependabot`) and `max_age_days`. `max_age_days` is
  required, and its value is a positive integer or `null`. `null` marks an
  identifier that is not a password and does not expire, such as an OIDC
  client ID. An absent section means the repo has not opted in, and
  `secrets: []` declares an empty set. — **Why:** the owner record requires
  a maximum age, so leaving it out should be an error. `agentic-java-demo`'s
  Azure IDs show that some declared names are not credentials. Treating an
  absent section as opted out follows the `boundaries` and `import-cycle`
  precedent.
- **Decision:** `environment` is rejected as a store, with a message naming
  it as not yet supported. — **Why:** organization and environment secrets
  are out of scope (vision §5), and an explicit rejection keeps the name
  free for later.
- **Decision:** the manifest's tooling lives in a new package
  `src/jk_standards/secrets_hygiene/`, not in `config.py`. `config.py` keeps
  only the per-repo declaration. — **Why:** R10's "lands in" names
  `config.py` for the declaration, and the manifest is operator-side data
  that no check reads. The package is not named `secrets`, to avoid the
  stdlib module's name.
- **Decision:** manifest top level: `version: 1`, `owner` (optional,
  defaulting to `gh`'s signed-in login), `repos_root` (optional, tilde
  expanded), `default_max_age_days` (default 90, applied to undeclared
  secrets) and `secrets:` (the entries above). Location: `--manifest`,
  else `JK_SECRETS_MANIFEST`, else `~/.config/jk-standards/secrets.yaml`
  (D2). A missing manifest is allowed. `audit` then treats every present
  secret as unmanaged. — **Why:** the vision says audit "needs nothing
  beyond a working `gh` sign-in".
- **Decision:** the `check` provider names are `anthropic`, `openrouter` and
  `github-token`, and the only `mint` value is `manual`. Both are validated
  now and implemented in M004. — **Why:** R13 and R16 name these. Validating
  them early catches typos before rotation needs them.
- **Decision (S02):** a `secrets.X` reference counts as a repo-secret use
  unless X is a `workflow_call` secret input of a workflow whose only
  trigger is `workflow_call`. It counts again when a local `./` caller
  passes `secrets: inherit`, and the finding names that caller. With
  explicit `secrets: {X: ${{ secrets.Y }}}`, Y is checked in the caller
  file. — **Why:** a callee's input is satisfied by its caller, and only
  `inherit` turns it back into a repo secret. This is the resolution the
  DoD names.
- **Decision (S02):** the Dependabot-store rule covers workflows triggered
  by `pull_request`, `pull_request_review` or `pull_request_review_comment`,
  directly or through local callers, in a repo with `.github/dependabot.yml`.
  `push` is not covered, and the doc says so. — **Why:** the DoD names
  `pull_request`. Dependabot runs a branch push only for workflows with
  unfiltered `push`, which is rare, and the hatch covers job-level actor
  guards.
- **Decision (S02):** the `# secrets-declared-ok: <reason>` marker counts
  only on the flagged line, and only with a non-empty reason. A bare marker
  does not suppress. — **Why:** the DoD says "exactly the flagged line", and
  escape-hatch discipline requires a written reason.
- **Decision (S03):** discovery looks only at the immediate children of
  the repos root. A child counts when it has `.git` (directory or worktree
  file) and an `origin` on github.com owned by the owner. Checkouts are
  deduped by `owner/name`, preferring a non-worktree checkout to read the
  declarations from, and archived repos are skipped with a note. —
  **Why:** this matches `~/dev`'s actual layout, and the worktrees there are
  on feature branches.
- **Decision (S03):** a repo whose secrets `gh` cannot list is reported, and
  makes the exit code 2 (audit incomplete). Findings alone give exit 1, and
  a clean run gives 0. — **Why:** an incomplete audit is not a clean result
  and not a findings result, and the CLI's exit 2 means "could not run as
  asked".
- **Decision (S03):** the S03 DoD says the live run should "reproduce the
  2026-12-07 inventory", which predates M002. That run is compared against
  the inventory adjusted for M002, which deleted jk-standards'
  `ANTHROPIC_API_KEY` and `ANTHROPIC_WORKSPACE_ID` from both stores. The
  evidence states the delta. — **Why:** the tree is the arbiter, and M002's
  deletions are recorded in `evidence/M002-S03.md`.
- **Decision:** the D6 post-merge proof that `/jk:close` left unrecorded
  goes into `evidence/M002-S03.md` in this branch's planning commit. Run
  49653453766 dispatched `skill-evals-federated.yml` on `main` at
  `a7e0ef3`. It passed with 10 evals in WIF mode and no stored key. —
  **Why:** `/jk:close` commits nothing, so the record has to ride a later
  PR. This was proposed at the close, and the commit is listed for review
  at the M003 gate.
- **Q:** approve the M003 design (the three plans and the choices above)
  so the run can execute unattended? — **A:** approved, run it.

## 2026-12-16 — executing M003/S01

- **Decision (judgment call, Task 2):** `Manifest.ambiguities()` from the
  plan became `Manifest.entries_for(repo, name)` returning every match.
  `audit` raises a config error when more than one entry matches a
  discovered repo's secret. — **Why:** ambiguity is a property of a
  discovered repo plus a name, so the manifest cannot compute it alone.
- **Decision (judgment call, Task 2):** unknown keys are rejected at every
  level of the manifest, in addition to the value-like keys. — **Why:** a
  misspelt `keychian:` would otherwise silently leave an entry without a
  value source. Strict rejection follows `config.py`'s "reject, never
  coerce" rule.

## 2026-12-16 — executing M003/S02

- **Decision (judgment call, Task 1):** a callee's effective events come
  only from callers that pass `secrets: inherit`, not from every local
  caller as design item 5 in the plan said. — **Why:** under an explicit
  mapping, the callee's references read the values the caller passes, and
  the caller's own `secrets.Y` is already checked under the caller's
  triggers. Propagating events on every call would report one secret twice,
  and on the wrong line.

## 2026-12-24 — executing M003/S03

- **Decision (judgment call, Task 2):** a secret present in a store its
  declaration does not list is `unmanaged` (`undeclared`), and its age is
  still judged by the declared maximum. — **Why:** a declaration is per
  store, but the maximum age belongs to the name.
- **Decision (judgment call, Task 2):** names and repo slugs compare
  case-insensitively, in the engine and in `Manifest.entries_for`. —
  **Why:** GitHub upper-cases secret names and ignores case in slugs, so an
  exact comparison would report a lower-case declaration as both missing
  and unmanaged.
- **Decision (judgment call, Task 2):** a repo whose config does not load
  keeps its inventory rows but gets no findings, and an entry whose scope
  covers an unreadable repo is not called orphaned. — **Why:** neither can
  be judged from what was read, and the result is already incomplete.
- **Decision (judgment call, Task 2):** the note for a config that does not
  load does not repeat the loader's message. — **Why:** that message can
  quote the file, and the standard's §3 forbids output that could repeat a
  value.
- **Decision (judgment call, Task 3):** finding no repositories exits 2. —
  **Why:** a mistyped owner or repos root would otherwise look like a clean
  audit.
- **Q (Task 4):** the live audit accounts for 11 of the 2026-12-07
  inventory's 12 secrets (13 if jk-standards' two stores are counted
  separately), and that inventory recorded only a total. Accept the
  difference and mark S03 done? — **A:** yes, accept the difference. The
  audit matches what GitHub holds today, and both stale Anthropic keys are
  flagged.
- **Q (review):** CodeQL failed on PR #157. Push a fix that stops manifest
  errors repeating what was written, then merge and close if every check
  passes? — **A:** yes.
