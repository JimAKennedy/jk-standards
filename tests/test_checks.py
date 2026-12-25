"""Fixture-repo tests for the static checks."""

import os
import subprocess
from pathlib import Path

import pytest

from jk_standards.checks import (
    action_pinning,
    behavioral_claims,
    boundaries,
    count_drift,
    doc_completeness,
    doc_taxonomy,
    file_line_refs,
    generated_freshness,
    research_provenance,
    skill_lint,
    snippet_regions,
    status_prose,
)
from jk_standards.config import (
    BoundaryRule,
    ClaimSource,
    Config,
    ConfigError,
    DocRoot,
    GeneratedDoc,
    SnippetMarkerSyntax,
    SourceRoot,
)


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# --- doc-taxonomy -----------------------------------------------------------


def test_missing_class_flagged(tmp_path):
    write(tmp_path, "docs/a.md", "# No front matter\n")
    assert doc_taxonomy.run(tmp_path, Config()) == 1


def test_invalid_class_flagged(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: bogus\n---\n# Doc\n")
    assert doc_taxonomy.run(tmp_path, Config()) == 1


def test_valid_class_passes(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\n# Doc\n")
    write(tmp_path, "docs/b.md", "---\nclass: archived\n---\n# Old\n")
    assert doc_taxonomy.run(tmp_path, Config()) == 0


# --- status-prose -----------------------------------------------------------


def test_undated_status_flagged(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nStatus: proposed\n")
    assert status_prose.run(tmp_path, Config()) == 1


def test_dated_status_passes(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nStatus: adopted (2026-07-25)\n")
    assert status_prose.run(tmp_path, Config()) == 0


def test_forbidden_phrase_flagged(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nThis is not yet implemented.\n")
    assert status_prose.run(tmp_path, Config()) == 1


def test_archived_docs_exempt_from_status_prose(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: archived\n---\nStatus: proposed\n")
    assert status_prose.run(tmp_path, Config()) == 0


def test_status_prose_accuracy_arm_skips_without_base(tmp_path, monkeypatch, capsys):
    # No --base and no GITHUB_BASE_REF: the accuracy arm must skip cleanly while
    # the presence arm still passes a well-formed dated Status line (D020).
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nStatus: adopted (2020-01-01)\n")
    assert status_prose.run(tmp_path, Config(), base=None) == 0
    out = capsys.readouterr().out
    assert "accuracy arm skipped — no base ref" in out


def test_status_prose_diff_is_status_only():
    # Only the Status line changed → Status-only edit, never a substantive change.
    status_only = (
        "@@ -1,3 +1,3 @@\n"
        "-Status: adopted (2020-01-01)\n"
        "+Status: adopted (2026-08-18)\n"
        " unchanged body\n"
    )
    assert status_prose._diff_is_status_only(status_only) is True
    # A body line changed alongside the Status line → substantive.
    mixed = status_only + "-old body\n+new body\n"
    assert status_prose._diff_is_status_only(mixed) is False
    # No changed lines at all → nothing to judge, not a Status-only edit.
    assert status_prose._diff_is_status_only("@@ -1 +1 @@\n context\n") is False


def test_status_prose_beyond_tolerance():
    # Strictly newer than the anchor, default window 0 → beyond tolerance.
    assert status_prose._beyond_tolerance("2026-01-01", "2026-01-02", 0) is True
    # Same day → not beyond tolerance.
    assert status_prose._beyond_tolerance("2026-01-01", "2026-01-01", 0) is False
    # Within a 7-day window → tolerated.
    assert status_prose._beyond_tolerance("2026-01-01", "2026-01-05", 7) is False
    # Beyond the 7-day window → flagged.
    assert status_prose._beyond_tolerance("2026-01-01", "2026-01-10", 7) is True
    # Unparseable date → fail open (never flag).
    assert status_prose._beyond_tolerance("not-a-date", "2026-01-10", 0) is False


# --- status-prose accuracy arm: git-fixture integration ---------------------
#
# The unit tests above exercise the accuracy arm's pure helpers in isolation.
# These drive status_prose.run end-to-end against a real git fixture repo so the
# diff-scoped flow — resolve base ref, intersect with changed_files, read the
# anchor, compare against last_touched_date, filter Status-only diffs — is proven
# as a whole, matching the slice's four-scenario demo.


def _git(root: Path, *args: str, date: str | None = None) -> None:
    env = dict(os.environ)
    if date is not None:
        stamp = f"{date}T12:00:00"
        env["GIT_AUTHOR_DATE"] = stamp
        env["GIT_COMMITTER_DATE"] = stamp
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)


def _init_repo(root: Path) -> None:
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test User")
    _git(root, "config", "commit.gpgsign", "false")


def _commit(root: Path, rel: str, text: str, msg: str, date: str | None = None) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(root, "add", rel)
    _git(root, "commit", "-q", "-m", msg, date=date)


def test_status_prose_accuracy_flags_stale_anchor_in_range(tmp_path, capsys):
    # (a) A gated doc whose Status anchor (2020) predates the commit that added
    # it (2024) — a substantive change in range after the anchor — is flagged,
    # with the distinct anchor-vs-last-touched error and the arm-ran summary.
    _init_repo(tmp_path)
    _commit(tmp_path, "seed.txt", "seed\n", "init")
    _git(tmp_path, "update-ref", "refs/heads/base", "HEAD")
    doc = "---\nclass: gated\n---\nStatus: adopted (2020-01-01)\n\nSubstantive body.\n"
    _commit(tmp_path, "docs/a.md", doc, "add doc", date="2024-05-01")
    assert status_prose.run(tmp_path, Config(), base="base") == 1
    captured = capsys.readouterr()
    assert "predates the doc's last commit in range" in captured.err
    assert "accuracy arm ran vs base" in captured.out


def test_status_prose_accuracy_ignores_status_only_edit(tmp_path):
    # (b) The only change since the anchor is the Status line itself (re-stamped
    # to a still-stale date, committed later) — beyond tolerance, but a
    # Status-only diff is never a substantive edit, so it is not flagged.
    _init_repo(tmp_path)
    v1 = "---\nclass: gated\n---\nStatus: adopted (2020-01-01)\n\nBody stays.\n"
    _commit(tmp_path, "docs/a.md", v1, "add doc", date="2020-01-01")
    _git(tmp_path, "update-ref", "refs/heads/base", "HEAD")
    v2 = "---\nclass: gated\n---\nStatus: adopted (2023-06-01)\n\nBody stays.\n"
    _commit(tmp_path, "docs/a.md", v2, "bump status only", date="2024-01-01")
    assert status_prose.run(tmp_path, Config(), base="base") == 0


def test_status_prose_accuracy_within_tolerance_not_flagged(tmp_path):
    # (c) A substantive body edit four days after the anchor: flagged under the
    # default zero window, tolerated under a 7-day window — the config knob is
    # what suppresses it, not the diff.
    _init_repo(tmp_path)
    v1 = "---\nclass: gated\n---\nStatus: adopted (2024-01-01)\n\nOriginal body.\n"
    _commit(tmp_path, "docs/a.md", v1, "add doc", date="2024-01-01")
    _git(tmp_path, "update-ref", "refs/heads/base", "HEAD")
    v2 = "---\nclass: gated\n---\nStatus: adopted (2024-01-01)\n\nEdited body, more words.\n"
    _commit(tmp_path, "docs/a.md", v2, "edit body", date="2024-01-05")
    assert status_prose.run(tmp_path, Config(), base="base") == 1
    assert status_prose.run(tmp_path, Config(status_date_tolerance_days=7), base="base") == 0


def test_status_prose_accuracy_skips_without_base_ref_presence_green(tmp_path, monkeypatch, capsys):
    # (d) The same stale-anchor doc that (a) flags: with no --base and no
    # GITHUB_BASE_REF the accuracy arm skips cleanly (never fails) while the
    # presence arm still passes the well-formed dated Status line.
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    _init_repo(tmp_path)
    doc = "---\nclass: gated\n---\nStatus: adopted (2020-01-01)\n\nSubstantive body.\n"
    _commit(tmp_path, "docs/a.md", doc, "add doc", date="2024-05-01")
    assert status_prose.run(tmp_path, Config(), base=None) == 0
    assert "accuracy arm skipped — no base ref" in capsys.readouterr().out


# --- file-line-refs ---------------------------------------------------------


def test_file_line_ref_in_doc_flagged(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nSee engine.cpp:42 for details.\n")
    assert file_line_refs.run(tmp_path, Config()) == 1


def test_file_line_ok_marker_exempts(tmp_path):
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\nPinned permalink engine.cpp:42 [file-line-ok]\n",
    )
    assert file_line_refs.run(tmp_path, Config()) == 0


def test_source_comment_scanned_code_ignored(tmp_path):
    write(
        tmp_path,
        "src/x.cpp",
        'auto s = "engine.cpp:42";\n// rotted ref engine.cpp:42\n',
    )
    cfg = Config(file_line_source_roots=[SourceRoot("src", [".cpp"])])
    assert file_line_refs.run(tmp_path, cfg) == 1


# --- count-drift ------------------------------------------------------------

TRIGGERS = [r"factory\s+presets?", r"chapters?\s+in\s+total"]


def test_hardcoded_count_flagged(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nShips 14 factory presets.\n")
    assert count_drift.run(tmp_path, Config(count_triggers=TRIGGERS)) == 1


def test_counts_ok_marker_exempts(tmp_path):
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\n<!-- counts-ok: worked example -->\nShips 14 factory presets.\n",
    )
    assert count_drift.run(tmp_path, Config(count_triggers=TRIGGERS)) == 0


def test_code_fence_exempt(tmp_path):
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\n```\n14 factory presets\n```\n",
    )
    assert count_drift.run(tmp_path, Config(count_triggers=TRIGGERS)) == 0


def test_counts_template_passes(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\n{counts.presets} factory presets.\n")
    assert count_drift.run(tmp_path, Config(count_triggers=TRIGGERS)) == 0


# --- behavioral-claims ------------------------------------------------------


def claims_config() -> Config:
    return Config(claim_sources=[ClaimSource("pytest", "checks_tests")])


def test_unresolved_citation_flagged(tmp_path):
    write(tmp_path, "checks_tests/test_a.py", "def test_real():\n    pass\n")
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nClamps [verified: test_a::test_ghost]\n")
    assert behavioral_claims.run(tmp_path, claims_config()) == 1


def test_resolved_citation_passes(tmp_path):
    write(tmp_path, "checks_tests/test_a.py", "def test_real():\n    pass\n")
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nClamps [verified: test_a::test_real]\n")
    assert behavioral_claims.run(tmp_path, claims_config()) == 0


def test_gtest_index_resolves(tmp_path):
    write(tmp_path, "cpp_tests/t.cpp", "TEST(HostTests, Determinism) {}\n")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\nDeterministic [verified: HostTests.Determinism]\n",
    )
    cfg = Config(claim_sources=[ClaimSource("gtest", "cpp_tests")])
    assert behavioral_claims.run(tmp_path, cfg) == 0


def test_unverified_marker_is_warning_not_error(tmp_path):
    write(tmp_path, "checks_tests/test_a.py", "def test_real():\n    pass\n")
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nSwings hard [⚠ unverified]\n")
    assert behavioral_claims.run(tmp_path, claims_config()) == 0


# --- action-pinning ---------------------------------------------------------

_WF = ".github/workflows/ci.yml"


def test_action_pinning_floating_ref_flagged(tmp_path):
    write(tmp_path, _WF, "jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v6\n")
    assert action_pinning.run(tmp_path, Config()) == 1


def test_action_pinning_sha_pinned_passes(tmp_path):
    sha = "a" * 40
    write(tmp_path, _WF, f"jobs:\n  build:\n    steps:\n      - uses: actions/checkout@{sha}\n")
    assert action_pinning.run(tmp_path, Config()) == 0


def test_action_pinning_marker_same_line_exempts(tmp_path):
    write(
        tmp_path,
        _WF,
        "jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v6  # action-pin-ok: pending SHA\n",
    )
    assert action_pinning.run(tmp_path, Config()) == 0


def test_action_pinning_marker_line_above_exempts(tmp_path):
    write(
        tmp_path,
        _WF,
        "jobs:\n  build:\n    steps:\n      # action-pin-ok: pending SHA\n      - uses: actions/checkout@v6\n",
    )
    assert action_pinning.run(tmp_path, Config()) == 0


def test_action_pinning_local_ref_accepted(tmp_path):
    write(tmp_path, _WF, "jobs:\n  build:\n    steps:\n      - uses: ./.github/actions/foo\n")
    assert action_pinning.run(tmp_path, Config()) == 0


def test_action_pinning_docker_image_flagged(tmp_path):
    # A `uses:` with no `@rev` at all (docker image / malformed) is not pinned.
    write(tmp_path, _WF, "jobs:\n  build:\n    steps:\n      - uses: docker://alpine\n")
    assert action_pinning.run(tmp_path, Config()) == 1


def test_action_pinning_missing_workflows_dir_skipped(tmp_path):
    assert action_pinning.run(tmp_path, Config()) == 0


def test_action_pinning_multiple_unpinned_counted(tmp_path):
    write(
        tmp_path,
        _WF,
        "jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v6\n      - uses: actions/setup-node@main\n",
    )
    assert action_pinning.run(tmp_path, Config()) == 2


# --- generated-freshness ----------------------------------------------------


def test_stale_generated_doc_flagged_and_restored(tmp_path):
    doc = write(tmp_path, "docs/gen.md", "---\nclass: generated\n---\nstale\n")
    cfg = Config(
        generated=[
            GeneratedDoc(
                "docs/gen.md", "printf -- '---\\nclass: generated\\n---\\nfresh\\n' > docs/gen.md"
            )
        ]
    )
    assert generated_freshness.run(tmp_path, cfg) == 1
    assert "stale" in doc.read_text()  # tracked content restored


def test_fresh_generated_doc_passes(tmp_path):
    write(tmp_path, "docs/gen.md", "fresh\n")
    cfg = Config(generated=[GeneratedDoc("docs/gen.md", "printf 'fresh\\n' > docs/gen.md")])
    assert generated_freshness.run(tmp_path, cfg) == 0


def shared_generator(tmp_path, a: str, b: str, command: str | None = None) -> Config:
    """Two generated docs written by one command, which also logs each run."""
    write(tmp_path, "a.md", a)
    write(tmp_path, "b.md", b)
    command = command or "echo new > a.md; echo new > b.md; echo run >> runs.log"
    return Config(generated=[GeneratedDoc("a.md", command), GeneratedDoc("b.md", command)])


def generated_bytes(root) -> dict[str, bytes | None]:
    paths = {name: root / name for name in ("a.md", "b.md")}
    return {name: p.read_bytes() if p.exists() else None for name, p in paths.items()}


@pytest.mark.parametrize("stale", ["a.md", "b.md"])
def test_generated_docs_sharing_a_command_each_report_drift(tmp_path, capsys, stale):
    """#153: the second doc's drift was compared with its own regenerated text."""
    cfg = shared_generator(
        tmp_path, *("old\n" if n == stale else "new\n" for n in ("a.md", "b.md"))
    )
    before = generated_bytes(tmp_path)

    assert generated_freshness.run(tmp_path, cfg) == 1
    assert f"file={stale}," in capsys.readouterr().err
    assert generated_bytes(tmp_path) == before


def test_generated_shared_command_runs_once(tmp_path):
    cfg = shared_generator(tmp_path, "new\n", "new\n")
    assert generated_freshness.run(tmp_path, cfg) == 0
    assert (tmp_path / "runs.log").read_text().splitlines() == ["run"]


def test_failing_generator_restores_every_doc_and_reports_each(tmp_path, capsys):
    cfg = shared_generator(tmp_path, "one\n", "two\n", "echo x > a.md; echo x > b.md; exit 3")
    before = generated_bytes(tmp_path)

    assert generated_freshness.run(tmp_path, cfg) == 2
    assert capsys.readouterr().err.count("generator failed") == 2
    assert generated_bytes(tmp_path) == before


def test_generator_that_writes_another_entrys_doc_does_not_hide_its_drift(tmp_path, capsys):
    """Different commands, same overlap: the first one regenerates the second's doc."""
    cfg = shared_generator(tmp_path, "new\n", "old\n")
    cfg.generated[1] = GeneratedDoc("b.md", "echo new > b.md")

    assert generated_freshness.run(tmp_path, cfg) == 1
    assert "file=b.md," in capsys.readouterr().err
    assert (tmp_path / "b.md").read_text() == "old\n"


def test_missing_generated_doc_is_reported_and_stays_missing(tmp_path, capsys):
    cfg = shared_generator(tmp_path, "new\n", "new\n")
    (tmp_path / "b.md").unlink()

    assert generated_freshness.run(tmp_path, cfg) == 1
    assert "generated doc missing" in capsys.readouterr().err
    assert generated_bytes(tmp_path) == {"a.md": b"new\n", "b.md": None}


def test_generator_that_deletes_its_doc_is_drift(tmp_path):
    cfg = shared_generator(tmp_path, "a\n", "b\n", "rm a.md; echo b > b.md")
    assert generated_freshness.run(tmp_path, cfg) == 1
    assert generated_bytes(tmp_path) == {"a.md": b"a\n", "b.md": b"b\n"}


def test_interrupted_generator_restores_every_doc(tmp_path, monkeypatch):
    cfg = shared_generator(tmp_path, "one\n", "two\n")

    def interrupted(*args, **kwargs):
        (tmp_path / "a.md").write_text("half")
        raise KeyboardInterrupt

    monkeypatch.setattr(generated_freshness.subprocess, "run", interrupted)
    with pytest.raises(KeyboardInterrupt):
        generated_freshness.run(tmp_path, cfg)
    assert generated_bytes(tmp_path) == {"a.md": b"one\n", "b.md": b"two\n"}


# --- snippet-regions --------------------------------------------------------


def snippet_config() -> Config:
    """Docs scan .md + .mdx; source roots cover poly-style shell/C++ markers."""
    return Config(
        snippet_doc_roots=[DocRoot("docs", [".md", ".mdx"])],
        snippet_source_roots=[SourceRoot("src", [".sh", ".cpp"])],
    )


def test_snippet_regions_codesnippet_mdx_resolves(tmp_path):
    # nfr-review-style <CodeSnippet region=...> resolves against its own file=.
    write(tmp_path, "src/host.cpp", "// region:determinism\nint x;\n// endregion\n")
    write(
        tmp_path,
        "docs/guide.mdx",
        'See below.\n<CodeSnippet file="src/host.cpp" region="determinism" />\n',
    )
    assert snippet_regions.run(tmp_path, snippet_config()) == 0


def test_snippet_regions_prose_resolves_shell_and_cpp(tmp_path):
    # poly-style `# region:` in shell and `// region:` in C++ both feed the
    # union that prose mentions resolve against.
    write(tmp_path, "src/build.sh", "# region:setup\necho hi\n")
    write(tmp_path, "src/host.cpp", "// region:render\nint y;\n")
    write(
        tmp_path,
        "docs/guide.md",
        "The setup lives at region:setup and rendering at region:render\n",
    )
    assert snippet_regions.run(tmp_path, snippet_config()) == 0


def test_snippet_regions_dangling_codesnippet_flagged_with_path_line(tmp_path, capsys):
    write(tmp_path, "src/host.cpp", "// region:real\nint z;\n")
    write(
        tmp_path,
        "docs/guide.mdx",
        'Intro line.\n<CodeSnippet file="src/host.cpp" region="ghost" />\n',
    )
    assert snippet_regions.run(tmp_path, snippet_config()) == 1
    err = capsys.readouterr().err
    assert "::error file=docs/guide.mdx,line=2::" in err
    assert "ghost" in err


def test_snippet_regions_dangling_prose_flagged_with_path_line(tmp_path, capsys):
    write(tmp_path, "src/build.sh", "# region:setup\necho hi\n")
    write(tmp_path, "docs/guide.md", "First line.\nRefers to region:missing here\n")
    assert snippet_regions.run(tmp_path, snippet_config()) == 1
    err = capsys.readouterr().err
    assert "::error file=docs/guide.md,line=2::" in err
    assert "missing" in err


def test_snippet_regions_codesnippet_missing_file_flagged(tmp_path, capsys):
    write(tmp_path, "docs/guide.mdx", '<CodeSnippet file="src/gone.cpp" region="x" />\n')
    assert snippet_regions.run(tmp_path, snippet_config()) == 1
    err = capsys.readouterr().err
    assert "src/gone.cpp" in err


def test_snippet_regions_escape_hatch_same_line(tmp_path):
    write(
        tmp_path,
        "docs/guide.md",
        "Refers to region:missing  <!-- snippet-region-ok: worked example -->\n",
    )
    assert snippet_regions.run(tmp_path, snippet_config()) == 0


def test_snippet_regions_escape_hatch_line_above(tmp_path):
    write(
        tmp_path,
        "docs/guide.mdx",
        "{/* snippet-region-ok: template placeholder */}\n"
        '<CodeSnippet file="src/gone.cpp" region="x" />\n',
    )
    assert snippet_regions.run(tmp_path, snippet_config()) == 0


def test_snippet_regions_no_source_roots_skips_prose(tmp_path):
    # With no source roots configured there is nothing to resolve prose against,
    # so bare `region:` mentions are not flagged.
    write(tmp_path, "docs/guide.md", "Mentions region:anything freely\n")
    cfg = Config(snippet_doc_roots=[DocRoot("docs", [".md"])])
    assert snippet_regions.run(tmp_path, cfg) == 0


def test_snippet_regions_per_file_type_marker_syntax(tmp_path):
    # A SQL file's `-- region:` marker is only recognized when the file type is
    # mapped to the `--` prefix via snippet_regions.markers.
    write(tmp_path, "src/schema.sql", "-- region:tables\nSELECT 1;\n")
    write(tmp_path, "docs/guide.md", "Schema at region:tables\n")
    cfg = Config(
        snippet_doc_roots=[DocRoot("docs", [".md"])],
        snippet_source_roots=[SourceRoot("src", [".sql"])],
        snippet_markers=[SnippetMarkerSyntax(extensions=[".sql"], prefixes=["--"])],
    )
    assert snippet_regions.run(tmp_path, cfg) == 0
    # Without the marker mapping, the default prefixes miss `--` and the mention
    # dangles.
    cfg_default = Config(
        snippet_doc_roots=[DocRoot("docs", [".md"])],
        snippet_source_roots=[SourceRoot("src", [".sql"])],
    )
    assert snippet_regions.run(tmp_path, cfg_default) == 1


# --- boundaries -------------------------------------------------------------


def _boundary_config(**overrides) -> Config:
    """A single rule: files under src/jk_standards/checks must not import cli."""
    params = {
        "from_dir": "src/jk_standards/checks",
        "forbid": r"jk_standards\.cli",
        "name": "checks-must-not-import-cli",
        "extensions": [".py"],
        "hint": "a check must not reach back into the CLI",
    }
    params.update(overrides)
    return Config(boundaries=[BoundaryRule(**params)])


def test_boundaries_no_rules_configured_skips(tmp_path):
    # With no boundaries section, the check is a clean no-op (T03 dogfood state).
    write(tmp_path, "src/jk_standards/checks/x.py", "from jk_standards.cli import main\n")
    assert boundaries.run(tmp_path, Config()) == 0


def test_boundaries_forbidden_reference_flagged_with_file_line(tmp_path, capsys):
    write(
        tmp_path,
        "src/jk_standards/checks/x.py",
        "import os\nfrom jk_standards.cli import main\n",
    )
    assert boundaries.run(tmp_path, _boundary_config()) == 1
    err = capsys.readouterr().err
    assert "::error file=src/jk_standards/checks/x.py,line=2::" in err
    assert "a check must not reach back into the CLI" in err


def test_boundaries_clean_tree_passes(tmp_path):
    write(tmp_path, "src/jk_standards/checks/x.py", "import os\n\n\ndef run():\n    pass\n")
    assert boundaries.run(tmp_path, _boundary_config()) == 0


def test_boundaries_extensions_filter_ignores_other_files(tmp_path):
    # A non-.py file carrying the forbidden text is not scanned.
    write(tmp_path, "src/jk_standards/checks/note.md", "mentions jk_standards.cli here\n")
    assert boundaries.run(tmp_path, _boundary_config()) == 0


def test_boundaries_ok_marker_same_line_suppresses(tmp_path):
    write(
        tmp_path,
        "src/jk_standards/checks/x.py",
        "from jk_standards.cli import main  # boundary-ok: bootstrap shim\n",
    )
    assert boundaries.run(tmp_path, _boundary_config()) == 0


def test_boundaries_ok_marker_line_above_suppresses(tmp_path):
    write(
        tmp_path,
        "src/jk_standards/checks/x.py",
        "# boundary-ok: bootstrap shim\nfrom jk_standards.cli import main\n",
    )
    assert boundaries.run(tmp_path, _boundary_config()) == 0


def test_boundaries_suppression_count_reported_in_summary(tmp_path, capsys):
    write(
        tmp_path,
        "src/jk_standards/checks/x.py",
        "from jk_standards.cli import main  # boundary-ok: shim\n",
    )
    assert boundaries.run(tmp_path, _boundary_config()) == 0
    out = capsys.readouterr().out
    assert "1 suppression(s) via boundary-ok" in out


def test_boundaries_missing_from_dir_skips_rule(tmp_path):
    # No source tree at all — the rule skips rather than crashing.
    assert boundaries.run(tmp_path, _boundary_config()) == 0


def test_boundaries_invalid_forbid_regex_is_a_violation(tmp_path, capsys):
    write(tmp_path, "src/jk_standards/checks/x.py", "import os\n")
    assert boundaries.run(tmp_path, _boundary_config(forbid="(unclosed")) == 1
    out = capsys.readouterr().out
    assert "invalid forbid pattern" in out


def test_boundaries_multiple_violations_counted(tmp_path):
    write(
        tmp_path,
        "src/jk_standards/checks/x.py",
        "from jk_standards.cli import main\nimport jk_standards.cli as c\n",
    )
    assert boundaries.run(tmp_path, _boundary_config()) == 2


# --- nfr-review parity ------------------------------------------------------
#
# These fixtures re-express nfr-review's portable scripts/lint_docs.py doc
# checks as jk-standards toolkit config, proving the toolkit produces the same
# pass/fail behavior lint_docs.py produces — without depending on the external
# nfr-review checkout (D003). Everything below is a tmp_path fixture:
#   * lint_docs.py check #3 (compliance.mdx "**N rules**" numeral vs the
#     compliance mapping) -> count-drift with a `rules\b` trigger over .mdx docs.
#   * lint_docs.py check #2 (CodeSnippet region markers resolve to real regions)
#     -> snippet-regions resolving <CodeSnippet region=...> against the source
#     tree.
# (lint_docs.py check #1 — rules.json length == rule_registry length — is a
# non-portable residual nfr-review keeps; it is documented, not tested here.)


def _nfr_count_config() -> Config:
    """nfr-review's compliance.mdx count check: a `rules\\b` trigger over the
    .mdx doc root that holds compliance.mdx."""
    return Config(
        doc_roots=[DocRoot("docs", [".mdx"])],
        count_triggers=[r"rules\b"],
    )


def test_nfr_count_drift_flags_hardcoded_rules_numeral(tmp_path):
    # Mirrors lint_docs.py #3 failing: a bare "**85 rules**" numeral drifts from
    # the compliance mapping the moment a rule is added or removed.
    write(
        tmp_path,
        "docs/compliance.mdx",
        "---\nclass: gated\n---\nThe registry enforces **85 rules** in total.\n",
    )
    assert count_drift.run(tmp_path, _nfr_count_config()) == 1


def test_nfr_count_drift_interpolated_rules_passes(tmp_path):
    # Mirrors lint_docs.py #3 passing once the numeral is interpolated from the
    # generated source of truth.
    write(
        tmp_path,
        "docs/compliance.mdx",
        "---\nclass: gated\n---\nThe registry enforces **{counts.rules} rules** in total.\n",
    )
    assert count_drift.run(tmp_path, _nfr_count_config()) == 0


def test_nfr_count_drift_counts_ok_marker_passes(tmp_path):
    # The `counts-ok` escape hatch matches lint_docs.py's worked-example allowance.
    write(
        tmp_path,
        "docs/compliance.mdx",
        "---\nclass: gated\n---\n<!-- counts-ok: worked example -->\n"
        "The registry enforces **85 rules** in total.\n",
    )
    assert count_drift.run(tmp_path, _nfr_count_config()) == 0


def _nfr_snippet_config() -> Config:
    """nfr-review's CodeSnippet region check: .mdx docs resolving
    <CodeSnippet region=...> against the rule-registry source tree."""
    return Config(
        snippet_doc_roots=[DocRoot("docs", [".mdx"])],
        snippet_source_roots=[SourceRoot("rules", [".ts"])],
    )


def test_nfr_snippet_regions_codesnippet_resolves(tmp_path):
    # Mirrors lint_docs.py #2 passing: the referenced region marker exists.
    write(
        tmp_path,
        "rules/registry.ts",
        "// region:enforcement\nexport const rules = [];\n// endregion\n",
    )
    write(
        tmp_path,
        "docs/compliance.mdx",
        'Enforcement lives here:\n<CodeSnippet file="rules/registry.ts" region="enforcement" />\n',
    )
    assert snippet_regions.run(tmp_path, _nfr_snippet_config()) == 0


def test_nfr_snippet_regions_dangling_codesnippet_flagged(tmp_path, capsys):
    # Mirrors lint_docs.py #2 failing: the referenced region marker is missing,
    # so the snippet silently rots. The finding carries the doc path and line.
    write(
        tmp_path,
        "rules/registry.ts",
        "// region:enforcement\nexport const rules = [];\n",
    )
    write(
        tmp_path,
        "docs/compliance.mdx",
        'Enforcement lives here:\n<CodeSnippet file="rules/registry.ts" region="ghost" />\n',
    )
    assert snippet_regions.run(tmp_path, _nfr_snippet_config()) == 1
    err = capsys.readouterr().err
    assert "::error file=docs/compliance.mdx,line=2::" in err
    assert "ghost" in err


# --- poly boundaries parity -------------------------------------------------
#
# poly's ARCHITECTURE.md states two boundary invariants its reusable DSP engine
# must hold. These fixtures re-express them as jk-standards boundary rules and
# prove the check generalizes beyond this repo's own two-rule dogfood — flagging
# real violations with file:line, honoring the C/C++ `// boundary-ok:` and
# shell/python `# boundary-ok:` escape hatches, and passing a clean tree —
# without depending on the external poly checkout (D003, mirroring the
# nfr-review parity precedent above).
#   * engine-isolation: engine/src MUST NOT reference the VST3 SDK. poly names
#     four forbidden header namespaces, enforced as one multi-pattern regex
#     alternation `vst3sdk|vstgui|public\.sdk|pluginterfaces`, so the DSP engine
#     stays plugin-format-agnostic and hostable under any wrapper.
#   * drumcore-independence: nothing under engine/ may reference `drumcore` —
#     the reusable engine cannot depend on the app-specific drumcore layer.

_VST3_FORBID = r"vst3sdk|vstgui|public\.sdk|pluginterfaces"

# The four forbidden VST3-SDK header namespaces poly's alternation guards, each
# as a realistic `#include` line under engine/src.
_VST3_INCLUDES = [
    "#include <vst3sdk/vst.h>",
    "#include <vstgui/lib/cview.h>",
    "#include <public.sdk/source/vst/vstaudioeffect.h>",
    "#include <pluginterfaces/base/funknown.h>",
]


def _poly_engine_isolation_config() -> Config:
    """poly's engine-isolation invariant: engine/src C/C++ sources must not
    reference the VST3 SDK (multi-pattern alternation over four headers)."""
    return Config(
        boundaries=[
            BoundaryRule(
                from_dir="engine/src",
                forbid=_VST3_FORBID,
                name="engine-isolation",
                extensions=[".cpp", ".h", ".hpp"],
                hint="the DSP engine must stay VST3-SDK-agnostic",
            )
        ]
    )


def _poly_drumcore_config(**overrides) -> Config:
    """poly's drumcore-independence invariant: nothing under engine/ may
    reference the app-specific drumcore layer. No extensions filter — the rule
    scans every file under engine/, including build scripts."""
    params = {
        "from_dir": "engine",
        "forbid": r"drumcore",
        "name": "drumcore-independence",
        "hint": "the reusable engine must not depend on drumcore",
    }
    params.update(overrides)
    return Config(boundaries=[BoundaryRule(**params)])


def test_poly_engine_isolation_flags_vst3_include_with_file_line(tmp_path, capsys):
    # A real engine-isolation violation: an engine source pulls in the VST3 SDK.
    # The finding carries the exact engine/src path, line, and the rule hint.
    write(
        tmp_path,
        "engine/src/render.cpp",
        "#include <cmath>\n#include <public.sdk/source/vst/vstaudioeffect.h>\n",
    )
    assert boundaries.run(tmp_path, _poly_engine_isolation_config()) == 1
    err = capsys.readouterr().err
    assert "::error file=engine/src/render.cpp,line=2::" in err
    assert "the DSP engine must stay VST3-SDK-agnostic" in err


def test_poly_engine_isolation_alternation_matches_each_header(tmp_path):
    # Each of the four forbidden header namespaces trips the alternation, proving
    # the multi-pattern `forbid` regex generalizes past a single literal.
    for i, include in enumerate(_VST3_INCLUDES):
        write(tmp_path, f"engine/src/dsp_{i}.cpp", f"{include}\nvoid process();\n")
    assert boundaries.run(tmp_path, _poly_engine_isolation_config()) == 4


def test_poly_engine_isolation_clean_tree_passes(tmp_path):
    # A format-agnostic engine tree — only standard-library and internal headers.
    write(tmp_path, "engine/src/render.cpp", '#include <cmath>\n#include "engine/dsp.h"\n')
    write(tmp_path, "engine/src/dsp.h", "#pragma once\nvoid process();\n")
    assert boundaries.run(tmp_path, _poly_engine_isolation_config()) == 0


def test_poly_engine_isolation_ok_marker_same_line_suppresses(tmp_path, capsys):
    # A genuinely-necessary SDK crossing waived in place on the `#include` line
    # with the C/C++ `// boundary-ok:` form.
    write(
        tmp_path,
        "engine/src/shim.cpp",
        "#include <pluginterfaces/base/funknown.h>  // boundary-ok: thin format shim\n",
    )
    assert boundaries.run(tmp_path, _poly_engine_isolation_config()) == 0
    assert "1 suppression(s) via boundary-ok" in capsys.readouterr().out


def test_poly_engine_isolation_ok_marker_line_above_suppresses(tmp_path):
    # The C/C++ `// boundary-ok:` marker on the line above the `#include` also
    # suppresses — matching the two-line escape-hatch contract.
    write(
        tmp_path,
        "engine/src/shim.cpp",
        "// boundary-ok: thin format shim\n#include <vstgui/lib/cview.h>\n",
    )
    assert boundaries.run(tmp_path, _poly_engine_isolation_config()) == 0


def test_poly_drumcore_independence_flags_with_file_line(tmp_path, capsys):
    # The drumcore-independence invariant: an engine source reaches into the
    # app-specific drumcore layer. Flagged with the engine/ path and line.
    write(
        tmp_path,
        "engine/src/voice.cpp",
        '#include "engine/dsp.h"\n#include "drumcore/kit.h"\n',
    )
    assert boundaries.run(tmp_path, _poly_drumcore_config()) == 1
    err = capsys.readouterr().err
    assert "::error file=engine/src/voice.cpp,line=2::" in err
    assert "the reusable engine must not depend on drumcore" in err


def test_poly_drumcore_ok_marker_shell_and_python_suppress(tmp_path, capsys):
    # The `# boundary-ok:` escape-hatch form works for shell and Python build
    # helpers under engine/ — proving the `.sh`/`.py` comment syntax is honored,
    # not just C/C++ `//`. Both crossings are waived, so the tree is clean and
    # the summary reports two live suppressions.
    write(
        tmp_path,
        "engine/scripts/gen.sh",
        "#!/usr/bin/env bash\npython drumcore/gen.py  # boundary-ok: build-time codegen only\n",
    )
    write(
        tmp_path,
        "engine/scripts/gen.py",
        "import drumcore  # boundary-ok: build-time codegen only\n",
    )
    assert boundaries.run(tmp_path, _poly_drumcore_config()) == 0
    assert "2 suppression(s) via boundary-ok" in capsys.readouterr().out


# --- research-provenance ----------------------------------------------------

BIB = "docs/references.md"


def _provenance_config(**overrides) -> Config:
    return Config(provenance_bib_file=BIB, **overrides)


def _write_bib(root: Path, *anchors: str) -> None:
    entries = "\n".join(f'- <span id="{a}">Author (Year). *Title*.</span>' for a in anchors)
    write(root, BIB, f"---\nclass: gated\n---\n# References\n\n{entries}\n")


def test_provenance_unconfigured_skips(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nSee [X](#ref-nowhere).\n")
    assert research_provenance.run(tmp_path, Config()) == 0


def test_provenance_missing_bib_file_flagged(tmp_path):
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nProse.\n")
    assert research_provenance.run(tmp_path, _provenance_config()) == 1


def test_provenance_duplicate_bib_ids_flagged_with_file_line(tmp_path, capsys):
    _write_bib(tmp_path, "ref-keil-1987", "ref-keil-1987")
    assert research_provenance.run(tmp_path, _provenance_config()) == 1
    assert f"::error file={BIB},line=7::" in capsys.readouterr().err


def test_provenance_dangling_citation_flagged_with_path_line(tmp_path, capsys):
    _write_bib(tmp_path, "ref-arom-1991")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\nThe referent concept is [Arom's](#fr-arom-1991).\n",
    )
    assert research_provenance.run(tmp_path, _provenance_config()) == 1
    assert "::error file=docs/a.md,line=4::" in capsys.readouterr().err


def test_provenance_resolved_citation_passes(tmp_path):
    _write_bib(tmp_path, "fr-arom-1991", "ref-1")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\nSee [Arom 1991](references.md#fr-arom-1991) and [1](#ref-1).\n",
    )
    assert research_provenance.run(tmp_path, _provenance_config()) == 0


def test_provenance_research_page_missing_sentence_flagged(tmp_path):
    _write_bib(tmp_path, "ref-1")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\nprovenance: research\n---\n"
        "Rules here.\n\n**Attribution:** Rule 1 is [1](#ref-1) summarised.\n",
    )
    assert research_provenance.run(tmp_path, _provenance_config()) == 1


def test_provenance_research_page_missing_attribution_flagged(tmp_path):
    _write_bib(tmp_path, "ref-1")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\nprovenance: research\n---\n"
        "Summarised from published scholarship — not original theory.\n",
    )
    assert research_provenance.run(tmp_path, _provenance_config()) == 1


def test_provenance_conformant_research_page_passes(tmp_path):
    _write_bib(tmp_path, "ref-1")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\nprovenance: research\n---\n"
        "Prior work restated — not original research.\n\n"
        "**Attribution:** Rule 1 is [1](#ref-1) summarised; all values are ours.\n",
    )
    assert research_provenance.run(tmp_path, _provenance_config()) == 0


def test_provenance_unmarked_page_needs_no_markers(tmp_path):
    # Citation resolution applies everywhere, but the sentence/Attribution
    # requirements bind only pages that opt in via `provenance: research`.
    _write_bib(tmp_path, "ref-1")
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nPlain prose citing [1](#ref-1).\n")
    assert research_provenance.run(tmp_path, _provenance_config()) == 0


def test_provenance_archived_docs_exempt(tmp_path):
    _write_bib(tmp_path, "ref-1")
    write(tmp_path, "docs/old.md", "---\nclass: archived\n---\nRotted cite [9](#ref-9).\n")
    assert research_provenance.run(tmp_path, _provenance_config()) == 0


def test_provenance_ok_marker_same_line_exempts(tmp_path):
    _write_bib(tmp_path, "ref-1")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\n"
        "External page [anchor](https://example.com/#ref-x) "
        "<!-- provenance-ok: not our bibliography -->\n",
    )
    assert research_provenance.run(tmp_path, _provenance_config()) == 0


def test_provenance_ok_marker_line_above_exempts(tmp_path):
    _write_bib(tmp_path, "ref-1")
    write(
        tmp_path,
        "docs/a.md",
        "---\nclass: gated\n---\n"
        "<!-- provenance-ok: not our bibliography -->\n"
        "External page [anchor](https://example.com/#ref-x).\n",
    )
    assert research_provenance.run(tmp_path, _provenance_config()) == 0


def test_provenance_custom_anchor_pattern(tmp_path):
    write(tmp_path, BIB, '---\nclass: gated\n---\n<span id="bib-arom"></span>\n')
    write(tmp_path, "docs/a.md", "---\nclass: gated\n---\nSee [Arom](#bib-nope).\n")
    cfg = _provenance_config(provenance_anchor_pattern=r"bib-[a-z]+")
    assert research_provenance.run(tmp_path, cfg) == 1


def test_provenance_invalid_anchor_pattern_is_a_violation(tmp_path):
    _write_bib(tmp_path, "ref-1")
    cfg = _provenance_config(provenance_anchor_pattern=r"(unclosed")
    assert research_provenance.run(tmp_path, cfg) == 1


# --- skill-lint -------------------------------------------------------------


def _write_skill(root: Path, dirname: str, name: str, description: str, body: str = "") -> Path:
    return write(
        root,
        f"skills/{dirname}/SKILL.md",
        f"---\nname: {name}\ndescription: {description}\n---\n\n{body}",
    )


def test_skill_lint_clean_skill_passes(tmp_path):
    _write_skill(tmp_path, "good", "good", "Use when testing the linter.")
    assert skill_lint.run(tmp_path, Config()) == 0


def test_skill_lint_name_dir_mismatch_flagged(tmp_path):
    _write_skill(tmp_path, "good", "other", "Use when testing the linter.")
    assert skill_lint.run(tmp_path, Config()) == 1


def test_skill_lint_missing_frontmatter_flagged(tmp_path):
    write(tmp_path, "skills/good/SKILL.md", "# No front-matter here\n")
    assert skill_lint.run(tmp_path, Config()) == 1


def test_skill_lint_missing_trigger_flagged(tmp_path):
    _write_skill(tmp_path, "good", "good", "A description with no trigger phrasing.")
    assert skill_lint.run(tmp_path, Config()) == 1


def test_skill_lint_dangling_asset_flagged(tmp_path):
    _write_skill(tmp_path, "good", "good", "Use when testing.", "Run `helper.sh` first.\n")
    assert skill_lint.run(tmp_path, Config()) == 1


def test_skill_lint_existing_asset_passes(tmp_path):
    _write_skill(tmp_path, "good", "good", "Use when testing.", "Run `helper.sh` first.\n")
    helper = write(tmp_path, "skills/good/helper.sh", "#!/bin/sh\n")
    helper.chmod(0o755)
    assert skill_lint.run(tmp_path, Config()) == 0


def test_skill_lint_nonexecutable_sh_flagged(tmp_path):
    _write_skill(tmp_path, "good", "good", "Use when testing.", "Run `helper.sh` first.\n")
    helper = write(tmp_path, "skills/good/helper.sh", "#!/bin/sh\n")
    helper.chmod(0o644)
    assert skill_lint.run(tmp_path, Config()) == 1


def test_skill_lint_py_asset_needs_no_exec_bit(tmp_path):
    _write_skill(tmp_path, "good", "good", "Use when testing.", "Run `python helper.py`.\n")
    helper = write(tmp_path, "skills/good/helper.py", "print('hi')\n")
    helper.chmod(0o644)
    assert skill_lint.run(tmp_path, Config()) == 0


def test_skill_lint_pathed_reference_ignored(tmp_path):
    _write_skill(tmp_path, "good", "good", "Use when testing.", "See `tests/foo.py` upstream.\n")
    assert skill_lint.run(tmp_path, Config()) == 0


def test_skill_lint_marker_exempts(tmp_path):
    _write_skill(
        tmp_path,
        "good",
        "good",
        "Use when testing.",
        "Run `helper.sh` first. <!-- skill-lint-ok: doc example, ships elsewhere -->\n",
    )
    assert skill_lint.run(tmp_path, Config()) == 0


def test_skill_lint_no_skills_dir_skips(tmp_path):
    assert skill_lint.run(tmp_path, Config()) == 0


# --- status-prose worktree arm (issue #117) ----------------------------------
#
# The range arm compares an anchor against the doc's last COMMIT, so a
# pre-commit run has nothing to compare and stays silent — the violation
# only appears in CI after the commit lands. The worktree arm closes that
# gap: an uncommitted substantive edit to an anchored gated doc is compared
# against today, with no base ref required.


def _wt_repo(tmp_path, anchor: str, body: str = "Original body.\n"):
    _init_repo(tmp_path)
    doc = f"---\nclass: gated\n---\nStatus: current ({anchor})\n\n{body}"
    _commit(tmp_path, "docs/a.md", doc, "add doc")
    return tmp_path


def test_worktree_arm_flags_dirty_substantive_edit_without_base(tmp_path, capsys):
    root = _wt_repo(tmp_path, "2020-01-01")
    (root / "docs/a.md").write_text(
        "---\nclass: gated\n---\nStatus: current (2020-01-01)\n\nEdited body.\n",
        encoding="utf-8",
    )
    assert status_prose.run(root, Config(), base=None) == 1
    assert "uncommitted" in capsys.readouterr().err


def test_worktree_arm_ignores_status_only_dirty_edit(tmp_path):
    root = _wt_repo(tmp_path, "2020-01-01")
    (root / "docs/a.md").write_text(
        "---\nclass: gated\n---\nStatus: current (2023-06-01)\n\nOriginal body.\n",
        encoding="utf-8",
    )
    assert status_prose.run(root, Config(), base=None) == 0


def test_worktree_arm_silent_on_clean_tree(tmp_path):
    root = _wt_repo(tmp_path, "2020-01-01")
    assert status_prose.run(root, Config(), base=None) == 0


def test_worktree_arm_passes_todays_anchor(tmp_path):
    import datetime

    today = datetime.date.today().isoformat()
    root = _wt_repo(tmp_path, today)
    (root / "docs/a.md").write_text(
        f"---\nclass: gated\n---\nStatus: current ({today})\n\nEdited body.\n",
        encoding="utf-8",
    )
    assert status_prose.run(root, Config(), base=None) == 0


def test_worktree_arm_ignores_untracked_docs(tmp_path):
    # Untracked docs are deliberately outside governance (iter_docs
    # intersects with git's tracked set so local runs agree with CI
    # checkouts); surfacing them is issue #96's scope, which #117 names
    # as a distinct mechanism. The arm must not see this doc at all.
    root = _wt_repo(tmp_path, "2020-01-01")
    write(root, "docs/new.md", "---\nclass: gated\n---\nStatus: current (2020-05-05)\n\nBody.\n")
    assert status_prose.run(root, Config(), base=None) == 0


def test_worktree_arm_respects_tolerance_window(tmp_path):
    import datetime

    near = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
    root = _wt_repo(tmp_path, near)
    (root / "docs/a.md").write_text(
        f"---\nclass: gated\n---\nStatus: current ({near})\n\nEdited body.\n",
        encoding="utf-8",
    )
    cfg = Config()
    cfg.status_date_tolerance_days = 7
    assert status_prose.run(root, cfg, base=None) == 0


# --- doc roots of the checks that walk their own (#155) ----------------------


def test_snippet_regions_file_root_is_scanned(tmp_path):
    write(tmp_path, "src/a.sh", "# region:real\n")
    write(tmp_path, "README.md", "See region:nope in the source.\n")
    cfg = snippet_config()
    cfg.snippet_doc_roots = [DocRoot("README.md")]
    assert snippet_regions.run(tmp_path, cfg) == 1


def test_provenance_file_root_is_scanned(tmp_path):
    write(tmp_path, BIB, '<a id="ref-real"></a> A work.\n')
    write(tmp_path, "README.md", "A claim [1](#ref-missing).\n")
    cfg = _provenance_config(provenance_doc_roots=[DocRoot("README.md")])
    assert research_provenance.run(tmp_path, cfg) == 1


def test_checks_with_their_own_roots_refuse_a_missing_one(tmp_path):
    write(tmp_path, "src/a.sh", "# region:real\n")
    write(tmp_path, BIB, '<a id="ref-real"></a> A work.\n')
    snippets = snippet_config()
    snippets.snippet_doc_roots = [DocRoot("nonexistent")]
    with pytest.raises(ConfigError, match="'nonexistent'"):
        snippet_regions.run(tmp_path, snippets)
    provenance = _provenance_config(provenance_doc_roots=[DocRoot("nonexistent")])
    with pytest.raises(ConfigError, match="'nonexistent'"):
        research_provenance.run(tmp_path, provenance)


# --- a class stated on a file root (#155) ------------------------------------


def _classed_readme(tmp_path, klass: str | None, text: str, **overrides) -> Config:
    write(tmp_path, "README.md", text)
    return Config(doc_roots=[DocRoot("README.md", klass=klass)], **overrides)


def test_root_class_satisfies_taxonomy_without_front_matter(tmp_path):
    assert doc_taxonomy.run(tmp_path, _classed_readme(tmp_path, "gated", "# R\n")) == 0
    assert doc_taxonomy.run(tmp_path, _classed_readme(tmp_path, None, "# R\n")) == 1


def test_root_class_outside_the_vocabulary_is_flagged(tmp_path, capsys):
    assert doc_taxonomy.run(tmp_path, _classed_readme(tmp_path, "gatde", "# R\n")) == 1
    assert "gatde" in capsys.readouterr().err


def test_root_class_disagreeing_with_front_matter_is_flagged(tmp_path, capsys):
    text = "---\nclass: archived\n---\n# R\n"
    assert doc_taxonomy.run(tmp_path, _classed_readme(tmp_path, "archived", text)) == 0
    assert doc_taxonomy.run(tmp_path, _classed_readme(tmp_path, "gated", text)) == 1
    err = capsys.readouterr().err
    assert "'archived'" in err
    assert "'gated'" in err


def test_root_class_is_honoured_by_status_prose(tmp_path):
    text = "Status: shipped\n"  # undated, so a gated doc fails
    assert status_prose.run(tmp_path, _classed_readme(tmp_path, "gated", text)) == 1
    assert status_prose.run(tmp_path, _classed_readme(tmp_path, "archived", text)) == 0


def test_root_class_is_honoured_by_count_drift(tmp_path):
    triggers = {"count_triggers": [r"checks?\s+ship"]}
    text = "12 checks ship today.\n"
    assert count_drift.run(tmp_path, _classed_readme(tmp_path, "gated", text, **triggers)) == 1
    assert count_drift.run(tmp_path, _classed_readme(tmp_path, "archived", text, **triggers)) == 0


def test_root_class_is_honoured_by_doc_completeness(tmp_path):
    write(tmp_path, ".github/docs-drift-map.yml", "version: 1\n")
    assert doc_completeness.run(tmp_path, _classed_readme(tmp_path, "gated", "# R\n")) == 1
    assert doc_completeness.run(tmp_path, _classed_readme(tmp_path, "archived", "# R\n")) == 0


def test_root_class_is_honoured_by_research_provenance(tmp_path):
    _write_bib(tmp_path, "ref-real")
    text = "A claim [1](#ref-missing).\n"
    bib = {"provenance_bib_file": BIB}
    assert research_provenance.run(tmp_path, _classed_readme(tmp_path, "gated", text, **bib)) == 1
    assert (
        research_provenance.run(tmp_path, _classed_readme(tmp_path, "archived", text, **bib)) == 0
    )


def test_class_on_a_directory_root_is_a_config_error(tmp_path):
    write(tmp_path, "docs/a.md", "# A\n")
    with pytest.raises(ConfigError, match="'docs'.*class"):
        doc_taxonomy.run(tmp_path, Config(doc_roots=[DocRoot("docs", klass="gated")]))
