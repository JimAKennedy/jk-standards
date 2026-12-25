---
class: plan
---

# M001/S02 plan — Doc roots that are files, or missing

Status: current (2026-12-24)

**Slice:** M001/S02, in `docs/plans/silent-passes/ledger.md`
**Rows:** D1, D2, D3, D4, D5
**Classification:** architectural; design below, approved with the milestone plan (2026-12-24)

## Task status

- [x] Task 1 — one doc-root walker, file roots and missing roots
- [x] Task 2 — a class on a file root

## Definition of Done

Copied from the ledger:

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

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `emit-fresh` | `jk-standards emit all --check` |
| `discipline` | `jk-standards all` (plus `--base origin/main`) |
| `gate` | `scripts/verify.sh` |

## Design

- `DocRoot` gains `klass: str | None = None` (the YAML key is `class`) and
  `implicit: bool = False`. Only the built-in default root is implicit.
- `config.walk_doc_roots(root, cfg, roots) -> list[Path]` replaces the three
  copies of the walk. For each root:
  - a file yields itself, whatever its extension;
  - a directory is walked as before (extensions, `exempt_dirs`);
  - anything else raises `ConfigError` naming the entry, unless it is
    implicit. The CLI already maps that to exit 2.
- The error is raised when a check walks the roots, not in `load_config`,
  so `secrets audit` still reads another repo's declarations.
- `iter_docs` keeps its git-tracked filter. When a file root is dropped by
  it, one line says the file was skipped because git does not track it.
- `config.doc_class(root, cfg, path, text) -> str | None` returns the
  front-matter class, else the class of the file root that names the path.
  The five checks that call `frontmatter.read_class` on a doc use it.
- `class:` on a directory root is a `ConfigError`, from the walk and with
  the entry named. `doc-taxonomy` reports front matter that disagrees with
  the root's class.

## Task 1 — one doc-root walker, file roots and missing roots

**Files:** `src/jk_standards/config.py`,
`src/jk_standards/checks/snippet_regions.py`,
`src/jk_standards/checks/research_provenance.py`, `tests/test_config.py`,
`tests/test_checks.py`, both configuration references, `CHANGELOG.md`.

1. Write the failing tests: a `README.md` root with no class fails
   `doc-taxonomy`; a file root ignores `extensions`; a missing root exits 2
   through the CLI and names the entry; the default `docs` root may be
   absent; an untracked file root prints the skip line; `snippet-regions`
   and `research-provenance` cover a file root and refuse a missing one;
   `load_config` alone does not raise for a missing root.
2. Run them and see them fail. `test_iter_docs_skips_missing_root` pins the
   old behaviour and is replaced by the error case.
3. Implement `walk_doc_roots` and use it in all three places.
4. Update the docs and CHANGELOG, stating the upgrade effect and that git
   does not keep empty directories. Run the validation set.

## Task 2 — a class on a file root

**Files:** `src/jk_standards/config.py`, the five checks that read a doc's
class, `tests/test_checks.py`, `tests/test_config.py`, both configuration
references.

1. Write the failing tests: with `class:` on a `README.md` root and no front
   matter, `doc-taxonomy` passes, `status-prose` checks a `gated` one,
   `count-drift` and `research-provenance` skip an `archived` one, and
   `doc-completeness` exempts an `archived` one; an invalid class fails
   `doc-taxonomy`; disagreeing front matter fails it; `class:` on a
   directory root is a config error.
2. Run them and see them fail, implement `doc_class`, run to green.
3. Re-emit, update the docs, run the validation set, tick the DoD, close
   the rows, append evidence.
