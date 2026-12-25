---
class: gated
---

# Configuration reference

Status: current (2026-12-24)

All project-specific surface lives in one file, `jk-standards.yaml`, at the
consuming repo's root (override with `--config`). Every key is optional; an
absent file yields defaults (doc root `docs/`, standard class vocabulary,
count-drift and behavioral-claims skipped because they need project input).

```yaml
version: 1

doc_roots:                    # where docs live; default: docs/ (*.md)
  - path: docs
    extensions: [".md"]
  - path: site/src/content/docs
    extensions: [".mdx"]
  - path: README.md           # a file is a root of that one doc
    class: gated              # its class, when it has no front matter

exempt_dirs:                  # prefix-matched; frozen dated records
  - docs/reviews/

taxonomy:
  classes: [generated, gated, archived]
  extra_files:                # root-level docs outside doc_roots
    - IMPLEMENTATION_PLAN.md

status_prose:
  forbidden_extra:            # project-specific banned phrases
    - pattern: 'Designed\s+For,\s+Not\s+Implemented'
      hint: forbidden section heading — describe current state or remove
  date_tolerance_days: 0      # accuracy arm: days a Status anchor may lag
                              # a doc's last commit before it is flagged

file_line_refs:
  extensions: [cpp, h, hpp, py, mjs, ts, md]   # ref extensions to match
  source_roots:               # source trees whose comments are scanned
    - path: engine/src
      extensions: [".cpp", ".h"]

count_drift:
  triggers:                   # inventory-scoped regex phrases
    - 'factory\s+presets?'
    - 'chapters?\s+in\s+total'

drift_map: .github/docs-drift-map.yml

doc_completeness:             # every doc_root doc mapped or declared
  exempt_classes: [archived]  # front-matter classes skipped (default: archived)

doc_drift:
  require_named_trailers: false   # true: a Docs-Not-Affected trailer must
                              # name the doc it excuses (default: false)
  deps_only_manifests:        # package.json files whose deps-only version
    - site/package.json       # bumps (Dependabot) don't trigger mappings


generated:                    # regenerate-and-diff pairs
  - doc: docs/engine-spec.md
    command: node scripts/generate-param-docs.mjs

behavioral_claims:
  sources:                    # test-index scrapers
    - type: gtest             # gtest | js | pytest
      path: tests
    - type: pytest
      path: tests

action_pinning:               # GitHub Actions uses: must be SHA-pinned
  workflow_dir: .github/workflows   # default; scanned recursively
  extensions: [".yml", ".yaml"]     # workflow file extensions to scan

snippet_regions:              # doc→region references resolve to real markers
  doc_roots:                  # docs scanned; default: top-level doc_roots
    - path: docs
      extensions: [".md", ".mdx"]
  source_roots:               # trees searched for region:<name> markers
    - path: engine/src
      extensions: [".cpp", ".h", ".sh"]
  markers:                    # per-file-type marker comment prefixes
    - extensions: [".sql"]
      prefixes: ["--"]

boundaries:                   # forbidden cross-directory references
  rules:
    - name: checks-must-not-import-cli
      from: src/jk_standards/checks   # directory scanned recursively
      forbid: 'jk_standards\.cli'     # regex a line MUST NOT match
      extensions: [".py"]             # files to scan; empty = all
      hint: a check must not reach back into the CLI

doc_coverage:                 # code no doc or docstring describes at all
  source_roots:               # trees the enumerator walks (Python or C++)
    - path: src/jk_standards
      extensions: [".py"]     # .py roots use the ast enumerator (default)
    - path: engine/src        # a C++ root needs the jk-standards[cpp] extra
      extensions: [".cpp", ".h"]   # C++ suffixes → tree-sitter-cpp enumerator
  doc_scopes:                 # dirs scanned for the whole-word "mention" signal
    - docs
    - site/src/content/docs

research_provenance:          # summarised research declares its provenance
  bib_file: site/src/content/docs/appendix-references.mdx   # opts the check in
  anchor_pattern: '(ref|fr)-[A-Za-z0-9-]+'    # citation-anchor id regex (default)
  phrase: 'not original (research|theory)'    # provenance-sentence regex (default)
  doc_roots:                  # docs scanned; default: top-level doc_roots
    - path: site/src/content/docs
      extensions: [".mdx"]

import_cycle:                 # module-level import cycles inside a package
  packages:                   # package dirs (relative to root) to scan
    - src/jk_standards        # absent/empty packages ⇒ check skips (passes 0)

workflow_permissions:         # reusable-workflow caller/callee token scopes
  workflow_dir: .github/workflows   # tree scanned (default)
  extensions: [".yml", ".yaml"]     # workflow filename suffixes (default)

workflow_concurrency:         # concurrency groups are ref-scoped or declared
  workflow_dir: .github/workflows   # tree scanned (default)
  extensions: [".yml", ".yaml"]     # workflow filename suffixes (default)
  global_locks:               # groups deliberately serialising the whole repo
    - pages                   # absent ⇒ every group must scope itself by ref
  ref_tokens:                 # expressions counting as per-ref scoping
    - github.ref              # (default list covers ref/ref_name/head_ref/…)

release_pins:                 # released versions tagged; pins resolve
  repo: OWNER/PROJ            # opts the check in; absent ⇒ check skips
  repo_url: https://github.com/OWNER/PROJ   # default: derived from repo
  changelog: CHANGELOG.md     # file whose ## [X.Y.Z] headings are checked
  extensions: [".md", ".mdx", ".yml", ".yaml"]   # files scanned for pins
  exclude:                    # path prefixes never scanned
    - MIGRATION-              # historical records keep their original pins
  untagged_versions:          # released without a tag; declared, not fixed
    - "0.2.0"                 # keeps the check a ratchet on future releases

secrets:                      # secrets the workflows use (docs/secrets-standard.md)
  - name: ANTHROPIC_API_KEY   # absent section ⇒ not opted in; [] ⇒ none used
    stores: [actions, dependabot]   # from actions | dependabot
    max_age_days: 90          # required; null = an identifier that never expires

ledger:                       # delivery ledgers (docs/ledger-standard.md)
  roots:                      # trees searched for ledger.md (default below)
    - docs/plans
  validations: .jk/validations.yml   # token -> command map (default)
```

The `status_prose` section's `date_tolerance_days` tunes the accuracy arm of
the `status-prose` check (a non-negative int, default `0`). The accuracy arm is
diff-scoped like doc-drift: for each gated doc changed against the base ref, it
compares the doc's `Status:` anchor date against the doc's own last commit in
range and flags an anchor that lags by more than the tolerance. `0` flags any
commit strictly newer than the anchor; raising it grants a grace window before a
stale-date fails the build. A doc whose only change since the anchor is the
`Status:` line itself is never flagged, and with no base ref the arm skips
cleanly. A value that is not a non-negative int (including a bool) raises a
config error surfaced as exit 2. See the
[checks reference](checks.md#status-prose) for the rule this field tunes.

The `doc_completeness` section's `exempt_classes` tunes the `doc-completeness`
check (a list of front-matter class names, default `[archived]`). A doc whose
front-matter `class` is in this list is skipped rather than required to be a
mapped `doc:` target or a `cannot_drift` entry — a deliberately frozen record
should not have to be registered. The exemption keys off the doc's own
front-matter class read at run time, not `cfg.generated`, so a generated-config
doc classed `gated` stays governed. Setting the list to a different class
exempts only that class; the success summary notes how many docs were exempted.
See the [checks reference](checks.md#doc-completeness) for the rule this field
tunes.

The `action_pinning` section tunes the `action-pinning` check: `workflow_dir`
is the tree scanned recursively for workflow files (default
`.github/workflows`) and `extensions` are the filename suffixes treated as
workflow files (default `.yml`, `.yaml`). Both have working defaults, so the
section is optional.

The `snippet_regions` section tunes the `snippet-regions` check.
`source_roots` are the trees scanned for `region:<name>` markers that prose
mentions resolve against — with none configured, prose scanning is skipped
and only `<CodeSnippet>` references (which name their own `file=`) are
validated. `markers` maps file extensions to the comment prefixes a marker
may follow, overriding the built-in `//`, `#`, and `<!-- -->` forms.
`doc_roots` narrows which docs are scanned, defaulting to the top-level
`doc_roots`. Every field defaults, so the section is optional. See the
[checks reference](checks.md#snippet-regions) for the rule these fields tune.

The `boundaries` section supplies the `boundaries` check with `rules`. Each
rule names a `from` directory (scanned recursively), a `forbid` regex a line
under it must not match, an optional `extensions` filter (empty scans every
file), an optional `name` shown on each finding, and an optional `hint`
explaining the boundary. `from` and `forbid` are required; a rule with neither
is meaningless. With no rules the check is skipped. See the
[checks reference](checks.md#boundaries) for the rule these fields tune.

The `doc_coverage` section tunes the `doc-coverage` check, which catches code
that no doc and no docstring describes at all. `source_roots` are the trees the
enumerator walks (each entry defaults to `.py` files); with none configured the
check has nothing to enumerate and trivially passes. A root whose entries carry
Python suffixes is walked with the `ast` enumerator, while a root with C++
suffixes (`.cpp`, `.cc`, `.cxx`, `.c++`, `.hpp`, `.hh`, `.hxx`, `.h++`, `.h`,
`.c`) is parsed with tree-sitter-cpp and enumerated by the public-declaration
heuristic — so the `engine/src` entry above adds C++ coverage alongside the
Python root. `doc_scopes` are the doc directories scanned for the whole-word
symbol "mention" OR-signal. Both fields default to empty, so the section is
optional.

An optional `module_min_percent` (an int in `[0, 100]`, unset by default) sets a
soft advisory floor: a module whose live documented-unit ratio falls below that
percentage emits a `::warning` (surfaced inline on the PR) and is tallied in the
check's summary line, but it is strictly advisory — it never fails the build. It
composes with, and is additive to, both the binary bare-module gate and the
per-module baseline ratchet (the ratchet's committed floor map lives at
`baselines/doc-coverage.json` and is recorded only through the
`doc-coverage --update-baseline` CLI flag; see below).

The C++ grammar is not a base dependency: install it with the optional extra,
`pip install jk-standards[cpp]`, which pulls in `tree-sitter` and
`tree-sitter-cpp`. When a C++ source root is configured but that extra is not
installed, the check degrades gracefully rather than failing — the C++ files
contribute zero units and a single summary line reports how many were skipped
and points at `jk-standards[cpp]`, so a grammar-less repo keeps working on the
zero-dependency default. See the [checks reference](checks.md#doc-coverage) for
the rule these fields tune.

The `research_provenance` section tunes the `research-provenance` check.
`bib_file` names the bibliography whose `id="..."` spans define the stable
citation anchors — configuring it is what opts the check in; with no
bibliography the check is skipped. `anchor_pattern` is the regex an anchor
id must match, `phrase` is the regex a research-derived page's provenance
sentence must match, and `doc_roots` narrows which docs are scanned,
defaulting to the top-level `doc_roots`. Everything but `bib_file`
defaults. See the [checks reference](checks.md#research-provenance) for the
rule these fields tune.

The `import_cycle` section supplies the `import-cycle` check with `packages`,
a list of Python package directories (relative to the root) whose module-level
import graph is scanned for cycles. An absent or empty `packages` list yields
no packages to scan, so the check skips (passes with 0 packages) — mirroring
`boundaries`' skip-when-unconfigured contract. A malformed section (a scalar
where a mapping is expected, a non-list `packages`, or a non-string entry)
raises a config error surfaced as exit 2 rather than a check failure. See the
[checks reference](checks.md#import-cycle) for the rule this field tunes.

The `workflow_permissions` section tunes the `workflow-permissions` check with
the same `workflow_dir` and `extensions` fields as `action_pinning`, kept
separate so a repository can scope the two independently. Both default to
`.github/workflows` and `.yml`/`.yaml`, so the section is optional.

The `workflow_concurrency` section tunes the `workflow-concurrency` check.
Alongside `workflow_dir` and `extensions`, `global_locks` names the groups that
are *meant* to serialise the whole repository — a Pages deploy, a shared
environment — so a deliberate global mutex is declared rather than
indistinguishable from a forgotten `github.ref`. An absent list declares none,
requiring every group to scope itself by ref. `ref_tokens` overrides what
counts as ref-scoping; the default covers `github.ref`, `github.ref_name`,
`github.head_ref`, the pull-request number contexts, `github.run_id`, and
`github.sha`. A non-list `global_locks`, or a non-string entry within it,
raises a config error surfaced as exit 2 — coercing `[5]` into `["5"]` would
declare a lock nobody wrote. See the
[checks reference](checks.md#workflow-concurrency) for the rule these fields
tune.

The `release_pins` section tunes the `release-pins` check. `repo` (an
`owner/name` slug) is what opts the check in — without it there is nothing to
recognise a pin to this project by, so the check skips; `repo_url` defaults to
the GitHub URL derived from it. `changelog` names the file whose `## [X.Y.Z]`
headings must each have a matching tag, and `extensions` the files scanned for
pins. `exclude` is a list of path prefixes never scanned, for historical
records — a migration note describing what a project actually adopted must keep
its original pin, and rewriting it would falsify the record.
`untagged_versions` records releases that shipped a changelog section but never
got a tag, so the check ratchets on future releases rather than relitigating
history; the count is reported on every run so the debt stays visible. A
non-list `untagged_versions`, or a non-string entry within it, raises a config
error surfaced as exit 2 — coercing `[0.7]` into `["0.7"]` would exempt a
string no changelog heading ever produces, leaving the real gap unguarded. See
the [checks reference](checks.md#release-pins) for the rules these fields tune.

The `secrets` section is the repo's half of the owner record the
[secrets standard](secrets-standard.md) requires for every long-lived secret: a
list of the secrets its workflows use, each with a `name`, the `stores` that
must hold it (`actions`, `dependabot`, or both) and a required `max_age_days`.
`max_age_days` is a positive integer, or `null` for an identifier that is not
a password and never expires (an OIDC client ID, say) — written explicitly so
"never" is always a choice. An absent section means the repo has not opted in;
`secrets: []` declares that its workflows use no secrets. Nothing is coerced: a
non-list section, a non-mapping entry, a missing key, a name that is not a
valid secret name or starts with GitHub's reserved `GITHUB_` prefix, a name
declared twice, an empty, unknown or duplicated store, the not-yet-supported
`environment` store, or an age that is not a positive integer or `null` raises
a config error surfaced as exit 2. Where each value lives, and how it is
checked and minted, is not written here: that is the operator's private
manifest, described in the standard.

The `ledger` section tunes the `ledger` check. `roots` lists the trees searched
for `ledger.md` files (default `docs/plans`); a repo with no ledger under them
reports itself skipped rather than failing. `validations` names the file
declaring the validation tokens a slice may cite — a `token: command` mapping,
default `.jk/validations.yml`. That indirection is what makes a ledger
portable: the ledger says which class of assurance a slice owes, and the repo
says how it is obtained, so the same token means `ctest` in a native project and
a Playwright run in a site. When the validations file is absent the token arm
skips and says so, rather than reporting every token as undeclared. See the
[ledger standard](ledger-standard.md) for the format itself and the
[checks reference](checks.md#ledger) for the rules.

## Doc roots

A `doc_roots` entry names a directory, searched recursively for its
`extensions`, or a single file such as `README.md`, which is checked whatever
its suffix. An entry you wrote that does not exist is a config error (exit 2)
that names it: a check that skipped it would report success for docs it never
opened. Git does not keep empty directories, so a root that only fills up
during a build is missing in a fresh checkout. When no `doc_roots` are
configured, the default `docs/` may be absent. A file root that git does not
track is not checked, and the output says so. The `doc_roots` under
`snippet_regions:` and `research_provenance:` follow the same rules for files
and missing entries.

A file root may also state its lifecycle class, for a doc such as a README
whose front matter would show on the page it is read from:
`{path: README.md, class: gated}`. Every check that reads a doc's class uses
it when the doc has no front matter of its own. When both are present and
disagree, `doc-taxonomy` fails. `class:` on a directory, or in the
`doc_roots` of a single check, is a config error.

## CLI

```
jk-standards <check-name> [--root DIR] [--config FILE] [--base REF]
jk-standards all            # every configured static check (+ doc-drift
                            # when --base or GITHUB_BASE_REF is available)
jk-standards list           # list check names
jk-standards emit <name>    # regenerate one drift-proof fixture under
                            # site/src/generated/; <name> is one of
                            # checks | config-schema | skills | coverage |
                            # doc-coverage | all
jk-standards emit <name> --check
                            # exit 1 if the on-disk fixture differs from
                            # what would be emitted now (CI drift gate)
jk-standards doc-coverage --update-baseline
                            # record/ratchet the per-module floor map at
                            # baselines/doc-coverage.json (never via emit, so
                            # a floor can never silently self-heal)
jk-standards doc-coverage --update-baseline --allow-regression
                            # with --update-baseline: permit a write that
                            # LOWERS an existing floor (refused otherwise)
jk-standards install-skills [vX.Y.Z|latest] [--dest DIR] [--force|--check|--update-lock]
                            # vendor skills from skills-lock.json
                            # (default dest .agents/skills); a version
                            # argument moves the lock to that release —
                            # verified upstream before any mutation — and
                            # reinstalls both asset kinds atomically
                            # ('latest' resolves via the newest published
                            # GitHub Release, not the newest tag)
jk-standards install-commands [vX.Y.Z|latest] [--dest DIR] [--force|--check]
                            # vendor workflow commands from the same lock file
                            # (default dest .claude/commands/jk, so a command
                            # arrives namespaced as /jk:<name>)
jk-standards oidc-claims    # decode a GitHub Actions OIDC token (raw JWT
                            # or token-endpoint JSON) from stdin and print
                            # its claims only; exit 1 = no token issued
jk-standards secrets audit [--manifest PATH] [--repos-root DIR] [--owner LOGIN] [--json]
                            # compare every local clone's secrets: section
                            # and the operator manifest with what GitHub
                            # holds, through gh; names and dates only.
                            # exit 1 = findings, 2 = could not run, or some
                            # repo could not be read
```

`--update-baseline` and `--allow-regression` are check flags, not emit verbs:
they belong to `jk-standards doc-coverage`, and `--allow-regression` is valid
only alongside `--update-baseline`.

Exit codes: 0 clean, 1 violations, 2 usage/config error. Checks whose
config section is empty report themselves as skipped rather than failing —
adoption is incremental by design.

## Consuming

Pre-commit (pin to a release tag):

```yaml
- repo: https://github.com/JimAKennedy/jk-standards
  rev: v0.19.0
  hooks:
    - id: doc-taxonomy
    - id: status-prose
    - id: file-line-refs
```

CI (the reusable workflow supplies checkout depth and base-ref wiring):

```yaml
jobs:
  doc-discipline:
    uses: JimAKennedy/jk-standards/.github/workflows/doc-discipline.yml@v0.19.0
```
