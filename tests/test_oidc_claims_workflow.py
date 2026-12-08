"""Shape tests for the reusable oidc-claims.yml workflow (secrets-hygiene M001/S01).

The decoder's never-print guarantee is tested in test_oidc_claims.py; these
tests pin the workflow half of it — the token is piped straight from curl
into the decoder, never held in a variable, extracted with jq, or echoed —
plus the triggers, permissions, and the no-token paths that must pass.
"""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "oidc-claims.yml"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _on(wf: dict) -> dict:
    # PyYAML reads a bare `on:` key as boolean True (YAML 1.1).
    return wf.get("on", wf.get(True))


def _decode_step_run() -> str:
    steps = _load(WORKFLOW)["jobs"]["claims"]["steps"]
    (step,) = [s for s in steps if s.get("name") == "Decode this run's OIDC claims"]
    return step["run"]


def test_triggers():
    on = _on(_load(WORKFLOW))
    inputs = on["workflow_call"]["inputs"]
    assert set(inputs) == {"toolkit-ref", "audience", "python-version"}
    assert inputs["audience"]["default"] == ""
    assert "schedule" in on
    assert "workflow_dispatch" in on


def test_permissions():
    assert _load(WORKFLOW)["permissions"] == {"contents": "read", "id-token": "write"}


def test_token_piped_never_held_or_echoed():
    run = _decode_step_run()
    assert "| jk-standards oidc-claims" in run
    assert "set -x" not in run
    assert "jq" not in run
    assert "$(curl" not in run
    for line in run.splitlines():
        if line.strip().startswith("echo"):
            assert "ACTIONS_ID_TOKEN_REQUEST_TOKEN" not in line


def test_no_token_paths_pass():
    run = _decode_step_run()
    assert 'if [ -z "${ACTIONS_ID_TOKEN_REQUEST_URL:-}" ]; then' in run
    assert 'if [ "$rc" -eq 1 ]; then' in run
    no_url_branch = run.split('if [ -z "${ACTIONS_ID_TOKEN_REQUEST_URL:-}" ]; then', 1)[1]
    assert no_url_branch.split("fi", 1)[0].rstrip().endswith("exit 0")


CI = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def test_ci_calls_diagnostic():
    job = _load(CI)["jobs"]["oidc-claims-smoke"]
    assert job["uses"] == "./.github/workflows/oidc-claims.yml"
    assert job["with"]["toolkit-ref"] == "${{ github.sha }}"
    assert job["with"]["audience"] == "https://api.anthropic.com"


def test_ci_complete_requires_diagnostic():
    gate = _load(CI)["jobs"]["ci-complete"]
    assert "oidc-claims-smoke" in gate["needs"]
    script = "\n".join(step.get("run", "") for step in gate["steps"])
    assert "needs.oidc-claims-smoke.result" in script
