"""skill-evals.yml (key) and skill-evals-federated.yml (WIF) stay twins.

secrets-hygiene M002/S02, R1. The federated sibling exists because WIF needs
`id-token: write` and GitHub refuses to start a called workflow whose job
asks for more than its caller grants — so WIF cannot live in skill-evals.yml
without breaking every key-only consumer. Two files means two copies of the
job steps; these tests keep the shared steps identical and pin the
differences that are the whole point.
"""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
KEY = REPO_ROOT / ".github" / "workflows" / "skill-evals.yml"
FED = REPO_ROOT / ".github" / "workflows" / "skill-evals-federated.yml"

SHARED_STEPS = ("checkout", "setup-python", "Install with the eval extra", "upload-artifact")


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _on(wf: dict) -> dict:
    return wf.get("on", wf.get(True))  # PyYAML reads bare `on:` as True


def _step_key(step: dict) -> str:
    if "uses" in step:
        return step["uses"].split("@", 1)[0].rsplit("/", 1)[-1]
    return step.get("name", "")


def _shared(wf: dict) -> dict:
    steps = wf["jobs"]["eval"]["steps"]
    return {_step_key(s): s for s in steps if _step_key(s) in SHARED_STEPS}


def test_only_the_sibling_requests_an_id_token():
    fed, key = _load(FED), _load(KEY)
    assert fed["jobs"]["eval"]["permissions"] == {"contents": "read", "id-token": "write"}
    assert "id-token" not in key.get("permissions", {})
    assert "permissions" not in key["jobs"]["eval"]


def test_sibling_never_touches_a_stored_key():
    code = [
        ln for ln in FED.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("#")
    ]
    assert not any("ANTHROPIC_API_KEY" in ln for ln in code)
    assert not any("secrets." in ln for ln in code)
    assert "secrets" not in _on(_load(FED))["workflow_call"]


def test_sibling_inputs_and_variable_fallback():
    fed = _load(FED)
    inputs = _on(fed)["workflow_call"]["inputs"]
    assert set(inputs) == {"federation-rule-id", "organization-id", "service-account-id"}
    assert all(i["default"] == "" for i in inputs.values())
    suite = next(s for s in fed["jobs"]["eval"]["steps"] if s.get("id") == "suite")
    env = suite["env"]
    assert env["ANTHROPIC_FEDERATION_RULE_ID"] == (
        "${{ inputs.federation-rule-id || vars.ANTHROPIC_FEDERATION_RULE_ID }}"
    )
    assert env["ANTHROPIC_ORGANIZATION_ID"] == (
        "${{ inputs.organization-id || vars.ANTHROPIC_ORGANIZATION_ID }}"
    )
    assert env["ANTHROPIC_SERVICE_ACCOUNT_ID"] == (
        "${{ inputs.service-account-id || vars.ANTHROPIC_SERVICE_ACCOUNT_ID }}"
    )
    assert "ANTHROPIC_API_KEY" not in env and "ANTHROPIC_WORKSPACE_ID" not in env


def test_sibling_logs_credential_mode_before_the_suite():
    steps = _load(FED)["jobs"]["eval"]["steps"]
    names = [s.get("name", "") for s in steps]
    log = names.index("Log the credential mode")
    assert log < [s.get("id") for s in steps].index("suite")
    assert "describe_mode" in steps[log]["run"]


def test_shared_steps_identical():
    assert _shared(_load(FED)) == _shared(_load(KEY))
    assert set(_shared(_load(KEY))) == set(SHARED_STEPS)


def test_notify_jobs_identical():
    assert _load(FED)["jobs"]["notify"] == _load(KEY)["jobs"]["notify"]


def test_drift_schedule_lives_on_the_sibling_only():
    # the weekly drift watch runs under WIF; the key workflow keeps only
    # workflow_call, so it never double-bills or goes red once the key is gone
    fed, key = _on(_load(FED)), _on(_load(KEY))
    assert fed["schedule"] == [{"cron": "17 6 * * 1"}]
    assert "workflow_dispatch" in fed
    assert set(key) == {"workflow_call"}
