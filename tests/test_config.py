"""Config-loading tests: every YAML branch of load_config + iter_docs."""

import subprocess
from pathlib import Path

import pytest

from jk_standards import gitutil
from jk_standards.config import (
    BoundaryRule,
    ClaimSource,
    Config,
    ConfigError,
    DocRoot,
    ForbiddenPhrase,
    GeneratedDoc,
    SourceRoot,
    iter_docs,
    load_config,
)


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# --- load_config: file resolution -------------------------------------------


def test_missing_config_returns_defaults(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.doc_roots == [DocRoot("docs")]
    assert cfg.taxonomy_classes == ["generated", "gated", "archived"]
    assert "py" in cfg.file_line_extensions
    assert cfg.drift_map == ".github/docs-drift-map.yml"


def test_explicit_config_path(tmp_path):
    write(tmp_path, "custom.yaml", "doc_roots:\n  - path: alt\n")
    cfg = load_config(tmp_path, tmp_path / "custom.yaml")
    assert cfg.doc_roots == [DocRoot("alt", [".md"])]


def test_top_level_non_mapping_raises(tmp_path):
    write(tmp_path, "jk-standards.yaml", "- one\n- two\n")
    with pytest.raises(ConfigError, match="top level must be a mapping"):
        load_config(tmp_path)


def test_empty_yaml_returns_defaults(tmp_path):
    write(tmp_path, "jk-standards.yaml", "")
    cfg = load_config(tmp_path)
    assert cfg.doc_roots == [DocRoot("docs")]


# --- doc_roots --------------------------------------------------------------


def test_doc_roots_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "doc_roots:\n  - path: src\n    extensions: ['.md', '.mdx']\n",
    )
    cfg = load_config(tmp_path)
    assert cfg.doc_roots == [DocRoot("src", [".md", ".mdx"])]


def test_doc_roots_missing_path_raises(tmp_path):
    write(tmp_path, "jk-standards.yaml", "doc_roots:\n  - extensions: ['.md']\n")
    with pytest.raises(ConfigError, match="missing required key 'path'"):
        load_config(tmp_path)


def test_doc_roots_default_extensions(tmp_path):
    write(tmp_path, "jk-standards.yaml", "doc_roots:\n  - path: src\n")
    cfg = load_config(tmp_path)
    assert cfg.doc_roots == [DocRoot("src", [".md"])]


# --- exempt_dirs ------------------------------------------------------------


def test_exempt_dirs_parsed(tmp_path):
    write(tmp_path, "jk-standards.yaml", "exempt_dirs: ['docs/archive', 'vendor']\n")
    cfg = load_config(tmp_path)
    assert cfg.exempt_dirs == ["docs/archive", "vendor"]


# --- taxonomy ---------------------------------------------------------------


def test_taxonomy_classes_and_extra_files_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "taxonomy:\n  classes: ['living', 'frozen']\n  extra_files: ['README.md']\n",
    )
    cfg = load_config(tmp_path)
    assert cfg.taxonomy_classes == ["living", "frozen"]
    assert cfg.taxonomy_extra_files == ["README.md"]


# --- status_prose -----------------------------------------------------------


def test_status_prose_forbidden_extra_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        (
            "status_prose:\n"
            "  forbidden_extra:\n"
            "    - pattern: '\\bcoming soon\\b'\n"
            "      hint: 'ship it or delete it'\n"
            "    - pattern: 'TBD'\n"
        ),
    )
    cfg = load_config(tmp_path)
    assert cfg.status_forbidden_extra == [
        ForbiddenPhrase(r"\bcoming soon\b", "ship it or delete it"),
        ForbiddenPhrase("TBD", "forbidden phrase"),
    ]


def test_status_prose_forbidden_extra_missing_pattern_raises(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "status_prose:\n  forbidden_extra:\n    - hint: nope\n",
    )
    with pytest.raises(ConfigError, match="missing required key 'pattern'"):
        load_config(tmp_path)


def test_status_date_tolerance_days_defaults_to_zero(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.status_date_tolerance_days == 0


def test_status_date_tolerance_days_parsed(tmp_path):
    write(tmp_path, "jk-standards.yaml", "status_prose:\n  date_tolerance_days: 7\n")
    cfg = load_config(tmp_path)
    assert cfg.status_date_tolerance_days == 7


def test_status_date_tolerance_days_rejects_bool(tmp_path):
    write(tmp_path, "jk-standards.yaml", "status_prose:\n  date_tolerance_days: true\n")
    with pytest.raises(ConfigError, match="must be a non-negative int"):
        load_config(tmp_path)


def test_status_date_tolerance_days_rejects_negative(tmp_path):
    write(tmp_path, "jk-standards.yaml", "status_prose:\n  date_tolerance_days: -1\n")
    with pytest.raises(ConfigError, match="must be >= 0"):
        load_config(tmp_path)


# --- file_line_refs ---------------------------------------------------------


def test_file_line_refs_extensions_strip_leading_dot(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "file_line_refs:\n  extensions: ['.py', 'js', '.tsx']\n",
    )
    cfg = load_config(tmp_path)
    assert cfg.file_line_extensions == ["py", "js", "tsx"]


def test_file_line_refs_source_roots_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        (
            "file_line_refs:\n"
            "  source_roots:\n"
            "    - path: src\n"
            "      extensions: ['.py']\n"
            "    - path: lib\n"
        ),
    )
    cfg = load_config(tmp_path)
    assert cfg.file_line_source_roots == [
        SourceRoot("src", [".py"]),
        SourceRoot("lib", []),
    ]


def test_file_line_refs_source_roots_missing_path_raises(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "file_line_refs:\n  source_roots:\n    - extensions: ['.py']\n",
    )
    with pytest.raises(ConfigError, match="missing required key 'path'"):
        load_config(tmp_path)


# --- count_drift ------------------------------------------------------------


def test_count_drift_triggers_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "count_drift:\n  triggers: ['factory presets', 'chapters']\n",
    )
    cfg = load_config(tmp_path)
    assert cfg.count_triggers == ["factory presets", "chapters"]


# --- drift_map --------------------------------------------------------------


def test_drift_map_override(tmp_path):
    write(tmp_path, "jk-standards.yaml", "drift_map: ops/drift.yml\n")
    cfg = load_config(tmp_path)
    assert cfg.drift_map == "ops/drift.yml"


def test_drift_map_default_when_absent(tmp_path):
    write(tmp_path, "jk-standards.yaml", "exempt_dirs: []\n")
    cfg = load_config(tmp_path)
    assert cfg.drift_map == ".github/docs-drift-map.yml"


# --- doc_drift.deps_only_manifests ------------------------------------------


def test_deps_only_manifests_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "doc_drift:\n  deps_only_manifests: ['package.json', 'pyproject.toml']\n",
    )
    cfg = load_config(tmp_path)
    assert cfg.deps_only_manifests == ["package.json", "pyproject.toml"]


# --- generated --------------------------------------------------------------


def test_generated_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "generated:\n  - doc: docs/api.md\n    command: 'make docs'\n",
    )
    cfg = load_config(tmp_path)
    assert cfg.generated == [GeneratedDoc("docs/api.md", "make docs")]


def test_generated_missing_doc_raises(tmp_path):
    write(tmp_path, "jk-standards.yaml", "generated:\n  - command: 'make docs'\n")
    with pytest.raises(ConfigError, match="missing required key 'doc'"):
        load_config(tmp_path)


def test_generated_missing_command_raises(tmp_path):
    write(tmp_path, "jk-standards.yaml", "generated:\n  - doc: docs/api.md\n")
    with pytest.raises(ConfigError, match="missing required key 'command'"):
        load_config(tmp_path)


# --- behavioral_claims.sources ---------------------------------------------


def test_claim_sources_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        (
            "behavioral_claims:\n"
            "  sources:\n"
            "    - type: pytest\n"
            "      path: tests\n"
            "    - type: gtest\n"
            "      path: cpp/tests\n"
        ),
    )
    cfg = load_config(tmp_path)
    assert cfg.claim_sources == [
        ClaimSource("pytest", "tests"),
        ClaimSource("gtest", "cpp/tests"),
    ]


def test_claim_sources_missing_type_raises(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "behavioral_claims:\n  sources:\n    - path: tests\n",
    )
    with pytest.raises(ConfigError, match="missing required key 'type'"):
        load_config(tmp_path)


def test_claim_sources_missing_path_raises(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "behavioral_claims:\n  sources:\n    - type: pytest\n",
    )
    with pytest.raises(ConfigError, match="missing required key 'path'"):
        load_config(tmp_path)


# --- boundaries -------------------------------------------------------------


def test_boundaries_rules_parsed(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        (
            "boundaries:\n"
            "  rules:\n"
            "    - name: checks-no-cli\n"
            "      from: src/jk_standards/checks\n"
            "      forbid: 'jk_standards\\.cli'\n"
            "      extensions: ['.py']\n"
            "      hint: a check must not import the CLI\n"
            "    - from: src/a\n"
            "      forbid: 'import b'\n"
        ),
    )
    cfg = load_config(tmp_path)
    assert cfg.boundaries == [
        BoundaryRule(
            from_dir="src/jk_standards/checks",
            forbid=r"jk_standards\.cli",
            name="checks-no-cli",
            extensions=[".py"],
            hint="a check must not import the CLI",
        ),
        BoundaryRule(from_dir="src/a", forbid="import b"),
    ]


def test_boundaries_missing_from_raises(tmp_path):
    write(tmp_path, "jk-standards.yaml", "boundaries:\n  rules:\n    - forbid: 'x'\n")
    with pytest.raises(ConfigError, match="missing required key 'from'"):
        load_config(tmp_path)


def test_boundaries_missing_forbid_raises(tmp_path):
    write(tmp_path, "jk-standards.yaml", "boundaries:\n  rules:\n    - from: src\n")
    with pytest.raises(ConfigError, match="missing required key 'forbid'"):
        load_config(tmp_path)


# --- doc_coverage.module_min_percent (advisory floor) ----------------------


def test_module_min_percent_default_is_none(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.doc_coverage_module_min_percent is None


def test_module_min_percent_absent_when_section_present(tmp_path):
    write(tmp_path, "jk-standards.yaml", "doc_coverage:\n  doc_scopes: ['docs']\n")
    cfg = load_config(tmp_path)
    assert cfg.doc_coverage_module_min_percent is None


@pytest.mark.parametrize("value", [0, 50, 100])
def test_module_min_percent_valid_values_accepted(tmp_path, value):
    write(tmp_path, "jk-standards.yaml", f"doc_coverage:\n  module_min_percent: {value}\n")
    cfg = load_config(tmp_path)
    assert cfg.doc_coverage_module_min_percent == value


@pytest.mark.parametrize("value", [101, -1])
def test_module_min_percent_out_of_range_raises(tmp_path, value):
    write(tmp_path, "jk-standards.yaml", f"doc_coverage:\n  module_min_percent: {value}\n")
    with pytest.raises(ConfigError, match=r"module_min_percent must be in \[0, 100\]"):
        load_config(tmp_path)


@pytest.mark.parametrize("literal", ["true", "false"])
def test_module_min_percent_bool_raises(tmp_path, literal):
    # YAML `true`/`false` parse to Python bool; bool is an int subclass, so it
    # must be rejected explicitly rather than coerced to 1/0.
    write(tmp_path, "jk-standards.yaml", f"doc_coverage:\n  module_min_percent: {literal}\n")
    with pytest.raises(ConfigError, match="module_min_percent must be an int"):
        load_config(tmp_path)


@pytest.mark.parametrize("literal", ["85.5", "'85'", "high"])
def test_module_min_percent_non_int_raises(tmp_path, literal):
    write(tmp_path, "jk-standards.yaml", f"doc_coverage:\n  module_min_percent: {literal}\n")
    with pytest.raises(ConfigError, match="module_min_percent must be an int"):
        load_config(tmp_path)


# --- doc_completeness.exempt_classes ----------------------------------------


def test_doc_completeness_exempt_classes_default(tmp_path):
    # Absent section (and absent config) defaults to exempting archived docs.
    assert load_config(tmp_path).doc_completeness_exempt_classes == ["archived"]
    write(tmp_path, "jk-standards.yaml", "doc_completeness:\n  exempt_classes: []\n")
    assert load_config(tmp_path).doc_completeness_exempt_classes == []


def test_doc_completeness_exempt_classes_override(tmp_path):
    write(
        tmp_path,
        "jk-standards.yaml",
        "doc_completeness:\n  exempt_classes: ['archived', 'legacy']\n",
    )
    cfg = load_config(tmp_path)
    assert cfg.doc_completeness_exempt_classes == ["archived", "legacy"]


# --- iter_docs --------------------------------------------------------------


def test_iter_docs_finds_matching_extensions(tmp_path):
    write(tmp_path, "docs/a.md", "x")
    write(tmp_path, "docs/b.txt", "x")
    write(tmp_path, "docs/c.mdx", "x")
    cfg = Config(doc_roots=[DocRoot("docs", [".md", ".mdx"])])
    result = [p.name for p in iter_docs(tmp_path, cfg)]
    assert result == ["a.md", "c.mdx"]


def test_iter_docs_missing_root_is_a_config_error_naming_it(tmp_path):
    write(tmp_path, "docs/a.md", "x")
    cfg = Config(doc_roots=[DocRoot("docs"), DocRoot("nonexistent")])
    with pytest.raises(ConfigError, match="'nonexistent'"):
        iter_docs(tmp_path, cfg)


def test_iter_docs_default_root_may_be_absent(tmp_path):
    """Nobody wrote the built-in `docs` root, so its absence is not a mistake."""
    assert iter_docs(tmp_path, Config()) == []


def test_written_docs_root_may_not_be_absent(tmp_path):
    write(tmp_path, "jk-standards.yaml", "doc_roots:\n  - path: docs\n")
    with pytest.raises(ConfigError, match="'docs'"):
        iter_docs(tmp_path, load_config(tmp_path))


def test_load_config_does_not_check_that_roots_exist(tmp_path):
    """`secrets audit` loads other repos' configs; a bad root must not stop it."""
    write(tmp_path, "jk-standards.yaml", "doc_roots:\n  - path: nonexistent\n")
    assert load_config(tmp_path).doc_roots == [DocRoot("nonexistent")]


def test_iter_docs_file_root_is_that_one_doc(tmp_path):
    write(tmp_path, "README.md", "x")
    write(tmp_path, "OTHER.md", "x")
    write(tmp_path, "docs/a.md", "x")
    # Extensions select files under a directory; a file named outright needs none.
    cfg = Config(doc_roots=[DocRoot("docs"), DocRoot("README.md", [".mdx"]), DocRoot("docs/a.md")])
    result = [p.relative_to(tmp_path).as_posix() for p in iter_docs(tmp_path, cfg)]
    assert result == ["docs/a.md", "README.md"]  # a doc reached twice is listed once


def test_iter_docs_says_when_a_file_root_is_untracked(tmp_path, capsys):
    _init_repo(tmp_path)
    write(tmp_path, "docs/a.md", "x")
    write(tmp_path, "README.md", "x")
    write(tmp_path, "TRACKED.md", "x")
    _git(tmp_path, "add", "docs/a.md", "TRACKED.md")
    cfg = Config(doc_roots=[DocRoot("docs"), DocRoot("README.md"), DocRoot("./TRACKED.md")])

    for _ in range(2):  # one line per run, however many checks ask
        assert [p.name for p in iter_docs(tmp_path, cfg)] == ["a.md", "TRACKED.md"]
    out = capsys.readouterr().out
    assert "TRACKED.md is a doc root" not in out
    assert out.count("README.md is a doc root but git does not track it — not checked") == 1


def test_iter_docs_skips_exempt_dirs(tmp_path):
    write(tmp_path, "docs/keep.md", "x")
    write(tmp_path, "docs/archive/old.md", "x")
    cfg = Config(doc_roots=[DocRoot("docs", [".md"])], exempt_dirs=["docs/archive"])
    result = [p.relative_to(tmp_path).as_posix() for p in iter_docs(tmp_path, cfg)]
    assert result == ["docs/keep.md"]


def test_iter_docs_skips_non_files(tmp_path):
    # rglob('*') matches directories too; the `is_file()` branch filters them.
    (tmp_path / "docs" / "subdir").mkdir(parents=True)
    write(tmp_path, "docs/a.md", "x")
    cfg = Config(doc_roots=[DocRoot("docs", [".md"])])
    result = [p.name for p in iter_docs(tmp_path, cfg)]
    assert result == ["a.md"]


# --- iter_docs: git-tracked filtering (T02) ---------------------------------


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _init_repo(root: Path) -> None:
    _git(root, "init", "-b", "main")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "Test")


def test_iter_docs_excludes_untracked_and_gitignored_in_repo(tmp_path):
    # Only the tracked sibling is governed; a gitignored doc and an
    # untracked-but-not-ignored doc under the same doc_root are dropped.
    _init_repo(tmp_path)
    write(tmp_path, "docs/tracked.md", "x")
    write(tmp_path, "docs/ignored.md", "x")
    write(tmp_path, "docs/untracked.md", "x")
    write(tmp_path, ".gitignore", "docs/ignored.md\n")
    _git(tmp_path, "add", "docs/tracked.md", ".gitignore")
    _git(tmp_path, "commit", "-m", "base")

    cfg = Config(doc_roots=[DocRoot("docs", [".md"])])
    result = [p.relative_to(tmp_path).as_posix() for p in iter_docs(tmp_path, cfg)]
    assert result == ["docs/tracked.md"]


def test_iter_docs_fails_open_and_reports_outside_repo(tmp_path, capsys):
    # A non-repo root cannot determine tracking → enumerate everything (fail
    # open) and name the degradation on a single summary line.
    write(tmp_path, "docs/a.md", "x")
    write(tmp_path, "docs/b.md", "x")
    cfg = Config(doc_roots=[DocRoot("docs", [".md"])])
    result = [p.name for p in iter_docs(tmp_path, cfg)]
    assert result == ["a.md", "b.md"]
    out = capsys.readouterr().out
    assert "iter_docs: git tracking unreadable" in out
    assert "fail-open" in out


def test_iter_docs_fails_open_and_reports_on_git_error(tmp_path, capsys, monkeypatch):
    # Distinct from the non-repo path: here git itself is unreadable (the runner
    # raises), so tracked_paths returns None and iter_docs must still enumerate
    # everything and name the degradation — a repo whose git errors is not a
    # licence to silently govern nothing.
    write(tmp_path, "docs/a.md", "x")
    write(tmp_path, "docs/b.md", "x")

    def boom(root, *args):
        raise gitutil.GitError("git unreadable")

    monkeypatch.setattr(gitutil, "_git", boom)
    cfg = Config(doc_roots=[DocRoot("docs", [".md"])])
    result = [p.name for p in iter_docs(tmp_path, cfg)]
    assert result == ["a.md", "b.md"]
    out = capsys.readouterr().out
    assert "iter_docs: git tracking unreadable" in out
    assert "fail-open" in out


# --- secrets: the per-repo declaration (secrets-hygiene M003/S01) ------------


def _secrets_cfg(tmp_path, body: str):
    write(tmp_path, "jk-standards.yaml", body)
    return load_config(tmp_path)


def test_secrets_absent_section_means_not_opted_in(tmp_path):
    assert _secrets_cfg(tmp_path, "version: 1\n").secrets is None


def test_secrets_empty_list_declares_an_empty_set(tmp_path):
    assert _secrets_cfg(tmp_path, "secrets: []\n").secrets == []


def test_secrets_entry_parses(tmp_path):
    from jk_standards.config import DeclaredSecret

    cfg = _secrets_cfg(
        tmp_path,
        "secrets:\n"
        "  - name: ANTHROPIC_API_KEY\n"
        "    stores: [dependabot, actions]\n"
        "    max_age_days: 90\n"
        "  - name: AZURE_CLIENT_ID\n"
        "    stores: [actions]\n"
        "    max_age_days: null\n",
    )
    assert cfg.secrets == [
        DeclaredSecret("ANTHROPIC_API_KEY", ["dependabot", "actions"], 90),
        DeclaredSecret("AZURE_CLIENT_ID", ["actions"], None),
    ]


def test_secret_stores_constant():
    from jk_standards.config import SECRET_STORES

    assert SECRET_STORES == ("actions", "dependabot")


@pytest.mark.parametrize(
    ("body", "fragment"),
    [
        ("secrets: {}\n", "must be a list"),
        ("secrets: [FOO]\n", "must be a mapping"),
        ("secrets:\n  - stores: [actions]\n    max_age_days: 1\n", "'name'"),
        ("secrets:\n  - name: FOO\n    max_age_days: 1\n", "'stores'"),
        ("secrets:\n  - name: FOO\n    stores: [actions]\n", "'max_age_days'"),
        ("secrets:\n  - name: 1FOO\n    stores: [actions]\n    max_age_days: 1\n", "name"),
        ("secrets:\n  - name: FOO-BAR\n    stores: [actions]\n    max_age_days: 1\n", "name"),
        ("secrets:\n  - name: GITHUB_PAT\n    stores: [actions]\n    max_age_days: 1\n", "GITHUB_"),
        ("secrets:\n  - name: FOO\n    stores: []\n    max_age_days: 1\n", "stores"),
        ("secrets:\n  - name: FOO\n    stores: actions\n    max_age_days: 1\n", "stores"),
        ("secrets:\n  - name: FOO\n    stores: [codespaces]\n    max_age_days: 1\n", "codespaces"),
        (
            "secrets:\n  - name: FOO\n    stores: [actions, actions]\n    max_age_days: 1\n",
            "duplicate",
        ),
        (
            "secrets:\n  - name: FOO\n    stores: [environment]\n    max_age_days: 1\n",
            "not yet supported",
        ),
        (
            "secrets:\n  - name: FOO\n    stores: [actions]\n    max_age_days: true\n",
            "max_age_days",
        ),
        ("secrets:\n  - name: FOO\n    stores: [actions]\n    max_age_days: 1.5\n", "max_age_days"),
        (
            "secrets:\n  - name: FOO\n    stores: [actions]\n    max_age_days: '90'\n",
            "max_age_days",
        ),
        ("secrets:\n  - name: FOO\n    stores: [actions]\n    max_age_days: 0\n", "max_age_days"),
        ("secrets:\n  - name: FOO\n    stores: [actions]\n    max_age_days: -5\n", "max_age_days"),
        (
            "secrets:\n"
            "  - name: FOO\n    stores: [actions]\n    max_age_days: 1\n"
            "  - name: FOO\n    stores: [dependabot]\n    max_age_days: 1\n",
            "declared twice",
        ),
    ],
)
def test_secrets_rejects_out_of_shape(tmp_path, body, fragment):
    with pytest.raises(ConfigError, match=None) as exc:
        _secrets_cfg(tmp_path, body)
    assert fragment in str(exc.value)


# --- doc_roots class: (#155) --------------------------------------------------


def test_doc_root_class_parsed(tmp_path):
    write(tmp_path, "jk-standards.yaml", "doc_roots:\n  - {path: README.md, class: gated}\n")
    assert load_config(tmp_path).doc_roots == [DocRoot("README.md", klass="gated")]


@pytest.mark.parametrize("value", ["[gated]", "''", "3", "null"])
def test_doc_root_class_must_be_a_name(tmp_path, value):
    write(tmp_path, "jk-standards.yaml", f"doc_roots:\n  - {{path: README.md, class: {value}}}\n")
    with pytest.raises(ConfigError, match="class"):
        load_config(tmp_path)


@pytest.mark.parametrize("section", ["snippet_regions", "research_provenance"])
def test_class_belongs_on_the_top_level_doc_roots(tmp_path, section):
    text = f"{section}:\n  doc_roots:\n    - {{path: README.md, class: gated}}\n"
    write(tmp_path, "jk-standards.yaml", text)
    with pytest.raises(ConfigError, match="top-level doc_roots"):
        load_config(tmp_path)


def test_doc_root_default_extensions_differ_by_section(tmp_path):
    """The checks that read MDX pages keep .mdx in their own default."""
    text = (
        "doc_roots:\n  - path: docs\n"
        "snippet_regions:\n  doc_roots:\n    - path: docs\n"
        "research_provenance:\n  doc_roots:\n    - path: docs\n"
    )
    write(tmp_path, "jk-standards.yaml", text)
    cfg = load_config(tmp_path)
    assert cfg.doc_roots[0].extensions == [".md"]
    assert cfg.snippet_doc_roots[0].extensions == [".md", ".mdx"]
    assert cfg.provenance_doc_roots[0].extensions == [".md", ".mdx"]


# --- doc_drift.require_named_trailers (#154) ----------------------------------


def test_require_named_trailers_defaults_off_and_parses(tmp_path):
    assert load_config(tmp_path).require_named_trailers is False
    write(tmp_path, "jk-standards.yaml", "doc_drift:\n  require_named_trailers: true\n")
    assert load_config(tmp_path).require_named_trailers is True


@pytest.mark.parametrize("value", ["'yes'", "1", "null", "[true]"])
def test_require_named_trailers_must_be_a_boolean(tmp_path, value):
    write(tmp_path, "jk-standards.yaml", f"doc_drift:\n  require_named_trailers: {value}\n")
    with pytest.raises(ConfigError, match="require_named_trailers"):
        load_config(tmp_path)
