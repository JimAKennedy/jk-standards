"""secrets-declared check tests (secrets-hygiene M003/S02, R19)."""

from pathlib import Path

from jk_standards.checks import secrets_declared
from jk_standards.config import load_config

DECL_ACTIONS = "secrets:\n  - name: FOO\n    stores: [actions]\n    max_age_days: 90\n"
DECL_BOTH = "secrets:\n  - name: FOO\n    stores: [actions, dependabot]\n    max_age_days: 90\n"


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def everything(capsys) -> str:
    """stdout (summaries) plus stderr (the ::error annotations)."""
    cap = capsys.readouterr()
    return cap.out + cap.err


def run(root: Path, config: str, workflows: dict[str, str], dependabot: bool = False) -> int:
    write(root, "jk-standards.yaml", config)
    for name, body in workflows.items():
        write(root, f".github/workflows/{name}", body)
    if dependabot:
        write(root, ".github/dependabot.yml", "version: 2\nupdates: []\n")
    return secrets_declared.run(root, load_config(root))


PUSH_FOO = """\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo hi
        env:
          FOO: ${{ secrets.FOO }}
"""

PR_FOO = PUSH_FOO.replace("on: push", "on: [push, pull_request]")


# --- opt-in ------------------------------------------------------------------


def test_absent_section_skips(tmp_path, capsys):
    assert run(tmp_path, "version: 1\n", {"ci.yml": PUSH_FOO}) == 0
    assert "no secrets: section" in everything(capsys)


def test_undeclared_reference_is_reported_at_its_line(tmp_path, capsys):
    assert run(tmp_path, "secrets: []\n", {"ci.yml": PUSH_FOO}) == 1
    out = everything(capsys)
    assert ".github/workflows/ci.yml" in out
    assert "line=8" in out or ":8:" in out
    assert "secrets.FOO" in out


def test_declared_reference_passes(tmp_path):
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": PUSH_FOO}) == 0


def test_github_token_is_exempt(tmp_path):
    wf = PUSH_FOO.replace("secrets.FOO", "secrets.GITHUB_TOKEN")
    assert run(tmp_path, "secrets: []\n", {"ci.yml": wf}) == 0


def test_bracket_form_is_found(tmp_path):
    wf = PUSH_FOO.replace("secrets.FOO", "secrets['FOO']")
    assert run(tmp_path, "secrets: []\n", {"ci.yml": wf}) == 1


def test_double_quoted_bracket_form_is_found(tmp_path):
    wf = PUSH_FOO.replace("secrets.FOO", 'secrets["FOO"]')
    assert run(tmp_path, "secrets: []\n", {"ci.yml": wf}) == 1


def test_commented_line_is_ignored(tmp_path):
    wf = PUSH_FOO.replace(
        "      - run: echo hi\n", "      # uses ${{ secrets.BAR }} once\n      - run: echo hi\n"
    )
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": wf}) == 0


def test_two_references_on_one_line_both_count(tmp_path):
    wf = PUSH_FOO.replace("${{ secrets.FOO }}", "${{ secrets.FOO }}${{ secrets.BAR }}")
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": wf}) == 1


# --- reusable workflows --------------------------------------------------------

CALLEE = """\
on:
  workflow_call:
    secrets:
      KEY:
        required: false
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - run: echo
        env:
          KEY: ${{ secrets.KEY }}
"""


def test_callee_input_is_not_a_repo_secret(tmp_path):
    assert run(tmp_path, "secrets: []\n", {"callee.yml": CALLEE}) == 0


def test_callee_with_another_trigger_uses_the_repo_secret(tmp_path):
    wf = CALLEE.replace("on:\n", "on:\n  workflow_dispatch:\n")
    assert run(tmp_path, "secrets: []\n", {"callee.yml": wf}) == 1


def caller(extra: str, trigger: str = "push") -> str:
    return f"on: {trigger}\njobs:\n  call:\n    uses: ./.github/workflows/callee.yml\n{extra}"


def test_inherit_makes_the_callee_input_a_repo_secret(tmp_path, capsys):
    n = run(
        tmp_path,
        "secrets: []\n",
        {"callee.yml": CALLEE, "ci.yml": caller("    secrets: inherit\n")},
    )
    assert n == 1
    out = everything(capsys)
    assert "callee.yml" in out
    assert "via inherit from .github/workflows/ci.yml" in out


def test_explicit_mapping_is_checked_in_the_caller(tmp_path, capsys):
    n = run(
        tmp_path,
        "secrets: []\n",
        {
            "callee.yml": CALLEE,
            "ci.yml": caller("    secrets:\n      KEY: ${{ secrets.FOO }}\n"),
        },
    )
    assert n == 1
    out = everything(capsys)
    assert "ci.yml" in out
    assert "secrets.FOO" in out


def test_inherit_cycle_terminates(tmp_path):
    a = (
        "on:\n  push:\n  workflow_call:\n"
        "jobs:\n  b:\n    uses: ./.github/workflows/b.yml\n    secrets: inherit\n"
    )
    b = (
        "on:\n  workflow_call:\n"
        "jobs:\n  a:\n    uses: ./.github/workflows/a.yml\n    secrets: inherit\n"
    )
    assert run(tmp_path, "secrets: []\n", {"a.yml": a, "b.yml": b}) == 0


# --- the Dependabot store --------------------------------------------------------


def test_pull_request_use_needs_the_dependabot_store(tmp_path, capsys):
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": PR_FOO}, dependabot=True) == 1
    assert "dependabot store" in everything(capsys)


def test_both_stores_declared_passes(tmp_path):
    assert run(tmp_path, DECL_BOTH, {"ci.yml": PR_FOO}, dependabot=True) == 0


def test_without_dependabot_config_the_store_is_not_required(tmp_path):
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": PR_FOO}) == 0


def test_push_only_workflow_needs_no_dependabot_store(tmp_path):
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": PUSH_FOO}, dependabot=True) == 0


def test_pull_request_reaches_a_callee_through_inherit(tmp_path, capsys):
    decl = "secrets:\n  - name: KEY\n    stores: [actions]\n    max_age_days: 90\n"
    n = run(
        tmp_path,
        decl,
        {"callee.yml": CALLEE, "ci.yml": caller("    secrets: inherit\n", "pull_request")},
        dependabot=True,
    )
    assert n == 1
    assert "callee.yml" in everything(capsys)


def test_mapping_form_triggers_are_read(tmp_path):
    wf = PUSH_FOO.replace("on: push", "on:\n  pull_request:\n    branches: [main]")
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": wf}, dependabot=True) == 1


def test_scalar_pull_request_trigger_is_read(tmp_path):
    wf = PUSH_FOO.replace("on: push", "on: pull_request")
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": wf}, dependabot=True) == 1


# --- the escape hatch ------------------------------------------------------------


def test_marker_with_reason_suppresses_the_line(tmp_path):
    wf = PUSH_FOO.replace(
        "${{ secrets.FOO }}", "${{ secrets.FOO }}  # secrets-declared-ok: set by the org"
    )
    assert run(tmp_path, "secrets: []\n", {"ci.yml": wf}) == 0


def test_marker_without_reason_does_not_suppress(tmp_path):
    wf = PUSH_FOO.replace("${{ secrets.FOO }}", "${{ secrets.FOO }}  # secrets-declared-ok")
    assert run(tmp_path, "secrets: []\n", {"ci.yml": wf}) == 1


def test_marker_on_the_line_above_does_not_suppress(tmp_path):
    wf = PUSH_FOO.replace(
        "        env:\n", "        # secrets-declared-ok: set by the org\n        env:\n"
    )
    assert run(tmp_path, "secrets: []\n", {"ci.yml": wf}) == 1


def test_marker_suppresses_the_dependabot_finding_too(tmp_path):
    wf = PR_FOO.replace(
        "${{ secrets.FOO }}", "${{ secrets.FOO }}  # secrets-declared-ok: job skips dependabot"
    )
    assert run(tmp_path, DECL_ACTIONS, {"ci.yml": wf}, dependabot=True) == 0


# --- this repository ------------------------------------------------------------


def test_this_repository_is_clean():
    root = Path(__file__).resolve().parents[1]
    assert secrets_declared.run(root, load_config(root)) == 0
