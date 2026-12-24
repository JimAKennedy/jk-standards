"""`jk-standards secrets audit` tests (secrets-hygiene M003/S03, R11).

Everything runs against a fake runner or a fake `gh`: no test reaches the
network, and the argv assertions pin that the adapter only ever reads metadata.
"""

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from jk_standards.secrets_hygiene.discovery import Checkout, discover, github_slug
from jk_standards.secrets_hygiene.gh import GhCli, GhError, SecretMeta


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
