"""`jk-standards secrets audit` tests (secrets-hygiene M003/S03, R11).

Everything runs against a fake runner or a fake `gh`: no test reaches the
network, and the argv assertions pin that the adapter only ever reads metadata.
"""

import json
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jk_standards.cli import main
from jk_standards.secrets_hygiene import cli as secrets_cli
from jk_standards.secrets_hygiene.audit import audit
from jk_standards.secrets_hygiene.discovery import Checkout, discover, github_slug
from jk_standards.secrets_hygiene.gh import GhCli, GhError, SecretMeta
from jk_standards.secrets_hygiene.manifest import (
    KeychainRef,
    Manifest,
    ManifestEntry,
    ManifestError,
)


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def make_repo(root: Path, name: str, origin: str | None) -> Path:
    path = root / name
    path.mkdir()
    git(path, "init", "-q")
    if origin is not None:
        git(path, "remote", "add", "origin", origin)
    return path


def make_worktree(repo: Path, path: Path) -> Path:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    git(repo, *identity, "commit", "-q", "--allow-empty", "--no-verify", "-m", "x")
    git(repo, "worktree", "add", "-q", "--detach", str(path))
    return path


class RecordingRunner:
    """Records every argv and replays one canned result."""

    def __init__(self, stdout: str = "", stderr: str = "", returncode: int = 0) -> None:
        self.calls: list[list[str]] = []
        self.result = (returncode, stdout, stderr)

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv)
        code, out, err = self.result
        return subprocess.CompletedProcess(argv, code, out, err)


# --- discovery ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "slug"),
    [
        ("https://github.com/o/r.git", "o/r"),
        ("https://github.com/o/r", "o/r"),
        ("https://user@github.com/o/r.git", "o/r"),
        ("git@github.com:o/r.git", "o/r"),
        ("ssh://git@github.com/o/r.git", "o/r"),
        ("https://github.com/o/dotted.name.git", "o/dotted.name"),
        ("https://gitlab.com/o/r.git", None),
        ("https://notgithub.com/o/r.git", None),
        ("https://example.com/github.com/o/r.git", None),
        ("/srv/git/r.git", None),
        ("https://github.com/o", None),
    ],
)
def test_github_slug(url, slug):
    assert github_slug(url) == slug


@pytest.mark.parametrize("origin", ["https://github.com/o/r.git", "git@github.com:o/r.git"])
def test_discovery_dedupes_worktrees_and_skips_the_rest(tmp_path, origin):
    root = tmp_path / "dev"
    root.mkdir()
    repo = make_repo(root, "r", origin)
    # Sorts before the repo, so first-seen-wins would pick the worktree.
    make_worktree(repo, root / "a-worktree")
    make_repo(root, "other", "https://github.com/someone-else/other.git")
    make_repo(root, "elsewhere", "https://gitlab.com/o/elsewhere.git")
    make_repo(root, "no-remote", None)
    (root / "plain-dir").mkdir()
    (root / "a-file").write_text("x", encoding="utf-8")

    assert discover(root, "o") == [Checkout(slug="o/r", path=repo)]


def test_discovery_keeps_a_worktree_only_slug(tmp_path):
    repo = make_repo(tmp_path, "r", "https://github.com/o/r.git")
    root = tmp_path / "dev"
    root.mkdir()
    worktree = make_worktree(repo, root / "wt")

    assert discover(root, "o") == [Checkout(slug="o/r", path=worktree)]


def test_discovery_matches_owner_case_insensitively(tmp_path):
    repo = make_repo(tmp_path, "r", "https://github.com/Octo-Org/r.git")

    assert discover(tmp_path, "octo-org") == [Checkout(slug="Octo-Org/r", path=repo)]


def test_discovery_does_not_inherit_an_enclosing_repo(tmp_path):
    outer = make_repo(tmp_path, "outer", "https://github.com/o/outer.git")
    (outer / "subdir").mkdir()

    assert discover(outer, "o") == []


# --- the gh adapter ----------------------------------------------------------


def test_list_secrets_argv_and_parsing():
    runner = RecordingRunner(stdout='[{"name":"API_KEY","updatedAt":"2026-01-02T03:04:05Z"}]')
    gh = GhCli(runner)

    expected = [SecretMeta("API_KEY", datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC))]
    assert gh.list_secrets("o/r", "actions") == expected
    assert gh.list_secrets("o/r", "dependabot") == expected
    base = ["gh", "secret", "list", "-R", "o/r", "--json", "name,updatedAt"]
    assert runner.calls == [base, [*base, "--app", "dependabot"]]


def test_list_secrets_rejects_an_unknown_store_without_calling_gh():
    runner = RecordingRunner(stdout="[]")
    with pytest.raises(ValueError, match="environment"):
        GhCli(runner).list_secrets("o/r", "environment")
    assert runner.calls == []


def test_is_archived_and_login():
    runner = RecordingRunner(stdout="true\n")
    assert GhCli(runner).is_archived("o/r") is True
    assert GhCli(RecordingRunner(stdout="false\n")).is_archived("o/r") is False
    assert runner.calls == [["gh", "api", "repos/o/r", "--jq", ".archived"]]

    runner = RecordingRunner(stdout="octocat\n")
    assert GhCli(runner).login() == "octocat"
    assert runner.calls == [["gh", "api", "user", "--jq", ".login"]]


def test_nonzero_exit_raises_with_stderr_first_line():
    runner = RecordingRunner(stderr="HTTP 403: Forbidden\nmore detail\n", returncode=1)
    with pytest.raises(GhError) as exc:
        GhCli(runner).list_secrets("o/r", "actions")
    assert "HTTP 403: Forbidden" in str(exc.value)
    assert "more detail" not in str(exc.value)


def test_missing_gh_raises_gh_error():
    def runner(argv):
        raise FileNotFoundError(argv[0])

    with pytest.raises(GhError, match="gh"):
        GhCli(runner).login()


@pytest.mark.parametrize(
    "stdout", ["not json", "{}", '[{"name":"X"}]', '[{"name":"X","updatedAt":"?"}]']
)
def test_unexpected_secret_list_output_raises_gh_error(stdout):
    with pytest.raises(GhError, match="unexpected output"):
        GhCli(RecordingRunner(stdout=stdout)).list_secrets("o/r", "actions")


def test_unexpected_archived_output_raises_gh_error():
    with pytest.raises(GhError, match="unexpected output"):
        GhCli(RecordingRunner(stdout="null\n")).is_archived("o/r")


def test_every_argv_the_adapter_builds_is_a_metadata_read():
    calls: list[list[str]] = []
    for stdout, use in [
        ("[]", lambda gh: gh.list_secrets("o/r", "actions")),
        ("[]", lambda gh: gh.list_secrets("o/r", "dependabot")),
        ("true", lambda gh: gh.is_archived("o/r")),
        ("me", lambda gh: gh.login()),
    ]:
        runner = RecordingRunner(stdout=stdout)
        use(GhCli(runner))
        calls += runner.calls

    public = {n for n in vars(GhCli) if not n.startswith("_")}
    assert public == {"list_secrets", "is_archived", "login"}  # a new method must be added above
    for argv in calls:
        assert (
            argv[:3] == ["gh", "secret", "list"]
            or argv[:3] == ["gh", "api", "user"]
            or (argv[:2] == ["gh", "api"] and argv[2].startswith("repos/"))
        )
        assert not {"-X", "--method", "-f", "-F", "--input"} & set(argv)


# --- the audit engine --------------------------------------------------------

NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)


class FakeGh:
    """An in-memory `gh`: ``stores[(slug, store)]`` maps a secret name to its age in days."""

    def __init__(self, stores=None, archived=(), unreadable=()) -> None:
        self.stores = stores or {}
        self.archived = set(archived)
        self.unreadable = set(unreadable)
        self.calls: list[tuple[str, ...]] = []

    def is_archived(self, slug):
        self.calls.append(("archived", slug))
        if slug in self.unreadable:
            raise GhError("gh api: HTTP 404: Not Found")
        return slug in self.archived

    def list_secrets(self, slug, store):
        self.calls.append(("list", slug, store))
        ages = self.stores.get((slug, store), {})
        return [SecretMeta(name, NOW - timedelta(days=age)) for name, age in ages.items()]

    def login(self):
        return "o"


def checkout(tmp_path: Path, name: str, config: str | None = None) -> Checkout:
    path = tmp_path / name
    path.mkdir()
    if config is not None:
        (path / "jk-standards.yaml").write_text(config, encoding="utf-8")
    return Checkout(slug=f"o/{name}", path=path)


def declares(*secrets: tuple[str, str, object]) -> str:
    """A config declaring (name, stores, max_age_days) secrets."""
    lines = [f"  - {{name: {n}, stores: {s}, max_age_days: {a}}}" for n, s, a in secrets]
    return "secrets:\n" + "\n".join(lines) + "\n"


def manifest(*entries: tuple[str, str, list[str] | None], default_age: int = 90) -> Manifest:
    """A manifest of (id, name, repos) entries."""
    return Manifest(
        path=Path("secrets.yaml"),
        exists=True,
        default_max_age_days=default_age,
        entries=[
            ManifestEntry(id=i, name=n, keychain=KeychainRef("s", i), repos=r)
            for i, n, r in entries
        ],
    )


def found(result) -> list[tuple]:
    return [(f.kind, f.repo, f.store, f.name) for f in result.findings]


KEY_ENTRY = ("key", "KEY", None)


def test_audit_clean(tmp_path):
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions, dependabot]", 90)))
    gh = FakeGh({("o/r", "actions"): {"KEY": 5}, ("o/r", "dependabot"): {"KEY": 6}})
    result = audit([repo], manifest(KEY_ENTRY), gh, NOW)

    assert result.findings == []
    assert result.exit_code == 0
    assert [(i.repo, i.store, i.name, i.age_days) for i in result.inventory] == [
        ("o/r", "actions", "KEY", 5),
        ("o/r", "dependabot", "KEY", 6),
    ]


def test_audit_stale_uses_the_declared_maximum(tmp_path):
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions]", 30)))
    gh = FakeGh({("o/r", "actions"): {"KEY": 31}})
    result = audit([repo], manifest(KEY_ENTRY), gh, NOW)

    assert found(result) == [("stale", "o/r", "actions", "KEY")]
    assert "31" in result.findings[0].detail
    assert "30" in result.findings[0].detail
    assert result.exit_code == 1


@pytest.mark.parametrize(("declared", "age"), [(30, 30), (365, 200), ("null", 5000)])
def test_audit_not_stale(tmp_path, declared, age):
    """At the limit, a declared maximum above the default, and a `null` maximum."""
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions]", declared)))
    gh = FakeGh({("o/r", "actions"): {"KEY": age}})

    assert found(audit([repo], manifest(KEY_ENTRY), gh, NOW)) == []


def test_audit_missing(tmp_path):
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions, dependabot]", 90)))
    gh = FakeGh({("o/r", "actions"): {"KEY": 1}})

    assert found(audit([repo], manifest(KEY_ENTRY), gh, NOW)) == [
        ("missing", "o/r", "dependabot", "KEY")
    ]


@pytest.mark.parametrize("config", [None, "secrets: []\n"])
def test_audit_undeclared_is_unmanaged_and_ages_by_the_default(tmp_path, config):
    repo = checkout(tmp_path, "r", config)
    gh = FakeGh({("o/r", "actions"): {"KEY": 11}})
    result = audit([repo], manifest(KEY_ENTRY, default_age=10), gh, NOW)

    assert found(result) == [
        ("stale", "o/r", "actions", "KEY"),
        ("unmanaged", "o/r", "actions", "KEY"),
    ]
    assert result.findings[1].detail == "undeclared"


def test_audit_present_in_a_store_it_is_not_declared_for(tmp_path):
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions]", 365)))
    gh = FakeGh({("o/r", "actions"): {"KEY": 200}, ("o/r", "dependabot"): {"KEY": 200}})
    result = audit([repo], manifest(KEY_ENTRY), gh, NOW)

    # The name's declared maximum still governs its age.
    assert found(result) == [("unmanaged", "o/r", "dependabot", "KEY")]
    assert result.findings[0].detail == "undeclared"


def test_audit_declared_without_a_manifest_entry_is_unmanaged(tmp_path):
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions]", 90)))
    gh = FakeGh({("o/r", "actions"): {"KEY": 1}})
    result = audit([repo], Manifest(path=Path("absent.yaml")), gh, NOW)

    assert found(result) == [("unmanaged", "o/r", "actions", "KEY")]
    assert result.findings[0].detail == "no manifest entry"


def test_audit_scoped_entry_covers_only_its_repos(tmp_path):
    repos = [checkout(tmp_path, n, declares(("KEY", "[actions]", 90))) for n in ("a", "b")]
    gh = FakeGh({("o/a", "actions"): {"KEY": 1}, ("o/b", "actions"): {"KEY": 1}})

    scoped = audit(repos, manifest(("key", "KEY", ["o/a"])), gh, NOW)
    assert found(scoped) == [("unmanaged", "o/b", "actions", "KEY")]
    assert found(audit(repos, manifest(KEY_ENTRY), gh, NOW)) == []


def test_audit_matches_names_and_repos_case_insensitively(tmp_path):
    """GitHub upper-cases secret names and treats slugs case-insensitively."""
    repo = checkout(tmp_path, "r", declares(("api_key", "[actions]", 90)))
    gh = FakeGh({("o/r", "actions"): {"API_KEY": 1}})

    assert found(audit([repo], manifest(("k", "Api_Key", ["O/R"])), gh, NOW)) == []


def test_audit_orphaned_entry(tmp_path):
    repo = checkout(tmp_path, "r", declares(("DECLARED", "[actions]", 90)))
    gh = FakeGh({("o/r", "actions"): {"PRESENT": 1}})
    entries = manifest(
        ("declared", "DECLARED", None), ("present", "PRESENT", None), ("gone", "GONE", None)
    )
    orphans = [f for f in audit([repo], entries, gh, NOW).findings if f.kind == "orphaned"]

    assert [(f.repo, f.store, f.name) for f in orphans] == [(None, None, "GONE")]
    assert "gone" in orphans[0].detail


def test_audit_skips_an_archived_repo(tmp_path):
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions]", 90)))
    gh = FakeGh({("o/r", "actions"): {"KEY": 500}}, archived=["o/r"])
    result = audit([repo], manifest(), gh, NOW)

    assert (result.findings, result.inventory) == ([], [])
    assert [n.repo for n in result.notes] == ["o/r"]
    assert result.exit_code == 0
    assert not [c for c in gh.calls if c[0] == "list"]


def test_audit_unreadable_repo_is_incomplete_and_wins_over_findings(tmp_path):
    repos = [checkout(tmp_path, "bad"), checkout(tmp_path, "stale")]
    gh = FakeGh({("o/stale", "actions"): {"KEY": 500}}, unreadable=["o/bad"])
    result = audit(repos, manifest(("k", "KEY", None), ("x", "MAYBE_IN_BAD", None)), gh, NOW)

    # MAYBE_IN_BAD could live in the repo we could not read: not called orphaned.
    assert {f.kind for f in result.findings} == {"stale", "unmanaged"}
    assert [n.repo for n in result.notes] == ["o/bad"]
    assert result.incomplete
    assert result.exit_code == 2


@pytest.mark.parametrize(
    "config",
    ["secrets: {hunter2: x}\n", "secrets: [hunter2]\n", "a: [hunter2\n", "taxonomy: [hunter2]\n"],
)
def test_audit_bad_repo_config_is_incomplete_and_never_quoted(tmp_path, config):
    repo = checkout(tmp_path, "r", config)
    gh = FakeGh({("o/r", "actions"): {"KEY": 500}})
    result = audit([repo], manifest(), gh, NOW)

    assert result.exit_code == 2
    assert result.findings == []  # without the declaration, nothing can be judged
    assert [n.repo for n in result.notes] == ["o/r"]
    assert "hunter2" not in result.notes[0].message


def test_audit_ambiguous_manifest_raises_before_any_gh_call(tmp_path):
    repo = checkout(tmp_path, "r")
    gh = FakeGh()
    with pytest.raises(ManifestError, match="KEY"):
        audit([repo], manifest(KEY_ENTRY, ("other", "KEY", ["o/r"])), gh, NOW)
    assert gh.calls == []


# --- the CLI verb ------------------------------------------------------------


@pytest.fixture
def cli(tmp_path, monkeypatch):
    """Run `jk-standards secrets audit` over a fake `gh` and fixed checkouts."""
    monkeypatch.setenv("JK_SECRETS_MANIFEST", str(tmp_path / "absent.yaml"))
    monkeypatch.setattr(secrets_cli, "_now", lambda: NOW)
    owners: list[str] = []

    def run(gh, checkouts, *args, root=True):
        def fake_discover(repos_root, owner):
            owners.append(owner)
            return checkouts

        monkeypatch.setattr(secrets_cli, "GhCli", lambda: gh)
        monkeypatch.setattr(secrets_cli, "discover", fake_discover)
        root_args = ["--repos-root", str(tmp_path)] if root else []
        return main(["secrets", "audit", *root_args, *args])

    run.owners = owners
    return run


MANIFEST_YAML = "secrets:\n  - {id: key, name: KEY, keychain: {service: s, account: a}}\n"


def test_cli_clean_exits_0(cli, tmp_path, capsys):
    path = tmp_path / "m.yaml"
    path.write_text(MANIFEST_YAML, encoding="utf-8")
    repo = checkout(tmp_path, "r", declares(("KEY", "[actions]", 90)))
    gh = FakeGh({("o/r", "actions"): {"KEY": 5}})

    assert cli(gh, [repo], "--manifest", str(path)) == 0
    out = capsys.readouterr().out
    assert re.search(r"^o/r +actions +KEY +2026-12-19 +5d$", out, re.M)
    assert "0 finding(s)" in out


def test_cli_findings_exit_1(cli, tmp_path, capsys):
    gh = FakeGh({("o/r", "actions"): {"KEY": 100}})

    assert cli(gh, [checkout(tmp_path, "r")]) == 1
    out = capsys.readouterr().out
    assert re.search(r"^stale +o/r +actions +KEY +100 days old, maximum 90$", out, re.M)
    assert re.search(r"^unmanaged +o/r +actions +KEY +undeclared$", out, re.M)
    assert "2 finding(s): 1 stale, 0 missing, 1 unmanaged, 0 orphaned" in out


def test_cli_incomplete_exits_2(cli, tmp_path, capsys):
    assert cli(FakeGh(unreadable=["o/r"]), [checkout(tmp_path, "r")]) == 2
    captured = capsys.readouterr()
    assert "o/r: could not be read" in captured.out
    assert "incomplete" in captured.err


def test_cli_json(cli, tmp_path, capsys):
    gh = FakeGh({("o/r", "actions"): {"KEY": 100}})

    assert cli(gh, [checkout(tmp_path, "r")], "--json") == 1
    data = json.loads(capsys.readouterr().out)
    assert data["inventory"] == [
        {
            "repo": "o/r",
            "store": "actions",
            "name": "KEY",
            "updated_at": "2026-09-15T12:00:00+00:00",
            "age_days": 100,
        }
    ]
    assert [f["kind"] for f in data["findings"]] == ["stale", "unmanaged"]
    assert data["counts"] == {"stale": 1, "missing": 0, "unmanaged": 1, "orphaned": 0}
    assert (data["notes"], data["incomplete"]) == ([], False)


def test_cli_without_a_repos_root_exits_2(cli, capsys):
    gh = FakeGh()
    assert cli(gh, [], root=False) == 2
    assert "--repos-root" in capsys.readouterr().err
    assert gh.calls == []


def test_cli_nonexistent_repos_root_exits_2(cli, tmp_path, capsys):
    assert cli(FakeGh(), [], "--repos-root", str(tmp_path / "nope"), root=False) == 2
    assert "not a directory" in capsys.readouterr().err


def test_cli_no_repos_found_exits_2(cli, capsys):
    """A mistyped owner or root must not look like a clean audit."""
    assert cli(FakeGh(), []) == 2
    assert "no repositories" in capsys.readouterr().err


def test_cli_manifest_error_exits_2(cli, tmp_path, capsys):
    path = tmp_path / "m.yaml"
    path.write_text("version: 9\n", encoding="utf-8")
    assert cli(FakeGh(), [checkout(tmp_path, "r")], "--manifest", str(path)) == 2
    assert "version" in capsys.readouterr().err


def test_cli_gh_failure_exits_2(cli, tmp_path, monkeypatch, capsys):
    gh = FakeGh()

    def signed_out():
        raise GhError("gh api: not logged in")

    monkeypatch.setattr(gh, "login", signed_out)
    assert cli(gh, [checkout(tmp_path, "r")]) == 2
    assert "not logged in" in capsys.readouterr().err


def test_cli_owner_and_root_resolution(cli, tmp_path):
    path = tmp_path / "m.yaml"
    path.write_text(f"owner: from-manifest\nrepos_root: {tmp_path}\n", encoding="utf-8")
    repo = checkout(tmp_path, "r")

    cli(FakeGh(), [repo], "--manifest", str(path), "--owner", "from-flag", root=False)
    cli(FakeGh(), [repo], "--manifest", str(path), root=False)
    cli(FakeGh(), [repo])
    assert cli.owners == ["from-flag", "from-manifest", "o"]


def test_cli_prints_only_names_stores_dates_and_labels(cli, tmp_path, capsys):
    """Every printed line matches a known shape, so nothing else can slip out."""
    repos = [
        checkout(tmp_path, "r", declares(("SENTINEL_A", "[actions, dependabot]", 1))),
        checkout(tmp_path, "old"),
    ]
    gh = FakeGh({("o/r", "actions"): {"SENTINEL_A": 9, "SENTINEL_B": 9}}, archived=["o/old"])

    assert cli(gh, repos) == 1
    captured = capsys.readouterr()
    row = r"o/r +(actions|dependabot) +SENTINEL_[AB]"
    details = (
        r"(\d+ days old, maximum \d+|undeclared|no manifest entry|declared but not in the store)"
    )
    shapes = [
        r"",
        r"repo +store +name +updated +age",
        rf"{row} +\d{{4}}-\d\d-\d\d +\d+d",
        rf"(stale|missing|unmanaged) +{row} +{details}",
        r"note: o/old: archived — skipped",
        r"secrets audit: 2 repo\(s\), 2 stored secret\(s\), \d+ finding\(s\): [\w ,]+",
    ]
    for line in captured.out.splitlines():
        assert any(re.fullmatch(s, line) for s in shapes), line
    assert captured.err == ""


FAKE_KEY = "sk-fake-0123456789"
ENTRY_YAML = "secrets:\n  - {id: k, name: KEY, keychain: {service: s, account: a}"


@pytest.mark.parametrize(
    "text",
    [
        f"{FAKE_KEY}",
        f"[{FAKE_KEY}]",
        f"a: [{FAKE_KEY}",
        f"{FAKE_KEY}: x",
        f"value: {FAKE_KEY}",
        f"version: {FAKE_KEY}",
        f"owner: [{FAKE_KEY}]",
        f"owner: {FAKE_KEY}",
        f"repos_root: [{FAKE_KEY}]",
        f"repos_root: /{FAKE_KEY}",
        f"default_max_age_days: {FAKE_KEY}",
        f"secrets: {FAKE_KEY}",
        f"secrets: [{FAKE_KEY}]",
        f"secrets: [{{id: [{FAKE_KEY}]}}]",
        f"secrets: [{{{FAKE_KEY}: x}}]",
        f"secrets: [{{id: k, value: {FAKE_KEY}}}]",
        f"secrets: [{{id: k, name: {FAKE_KEY}}}]",
        f"secrets: [{{id: {FAKE_KEY}}}]",
        f"secrets: [{{id: k, keychain: {FAKE_KEY}}}]",
        f"secrets: [{{id: k, keychain: {{{FAKE_KEY}: x}}}}]",
        f"secrets: [{{id: k, keychain: {{service: [{FAKE_KEY}]}}}}]",
        f"{ENTRY_YAML}, repos: {FAKE_KEY}}}",
        f"{ENTRY_YAML}, repos: [{FAKE_KEY}]}}",
        f"{ENTRY_YAML}, check: {FAKE_KEY}}}",
        f"{ENTRY_YAML}, mint: {FAKE_KEY}}}",
        "secrets:\n"
        + f"  - {{id: {FAKE_KEY}, name: K, keychain: {{service: s, account: a}}}}\n" * 2,
    ],
)
def test_cli_manifest_errors_never_repeat_what_was_written(cli, tmp_path, capsys, text):
    """A value pasted into the wrong field must not reach the terminal (standard §3)."""
    path = tmp_path / "m.yaml"
    path.write_text(text, encoding="utf-8")
    # Without --repos-root for the repos_root cases, so the manifest's value is used.
    root = "repos_root" not in text
    assert cli(FakeGh(), [], "--manifest", str(path), root=root) == 2
    captured = capsys.readouterr()
    assert captured.err
    assert FAKE_KEY not in captured.out + captured.err
