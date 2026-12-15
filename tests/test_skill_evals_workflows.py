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


# --- callers: ci.yml and release.yml (M002/S02, R1/R4/R5) -------------------

CI = REPO_ROOT / ".github" / "workflows" / "ci.yml"
RELEASE = REPO_ROOT / ".github" / "workflows" / "release.yml"
FED_INPUTS = {
    "federation-rule-id": "${{ vars.ANTHROPIC_FEDERATION_RULE_ID }}",
    "organization-id": "${{ vars.ANTHROPIC_ORGANIZATION_ID }}",
    "service-account-id": "${{ vars.ANTHROPIC_SERVICE_ACCOUNT_ID }}",
}


def test_ci_calls_the_federated_sibling_without_secrets():
    job = _load(CI)["jobs"]["skill-evals"]
    assert job["uses"] == "./.github/workflows/skill-evals-federated.yml"
    assert job["with"] == FED_INPUTS
    assert "secrets" not in job


def test_release_calls_the_federated_sibling_with_id_token():
    job = _load(RELEASE)["jobs"]["skill-evals"]
    assert job["uses"] == "./.github/workflows/skill-evals-federated.yml"
    assert job["with"] == FED_INPUTS
    assert "secrets" not in job
    assert job["permissions"] == {"contents": "read", "id-token": "write", "issues": "write"}


def _eval_paths_run() -> str:
    steps = _load(CI)["jobs"]["eval-paths"]["steps"]
    return "\n".join(s.get("run", "") for s in steps)


def test_eval_paths_decides_admission_with_visible_notices():
    job = _load(CI)["jobs"]["eval-paths"]
    assert job["outputs"]["admitted"] == "${{ steps.admit.outputs.admitted }}"
    admit = next(s for s in job["steps"] if s.get("id") == "admit")
    env = admit["env"]
    assert env["HEAD_REPO"] == "${{ github.event.pull_request.head.repo.full_name }}"
    assert env["PR_AUTHOR"] == "${{ github.event.pull_request.user.login }}"
    run = admit["run"]
    assert run.count("::notice::") == 2  # one per skip reason: fork, Dependabot
    assert "D5" in run  # the Dependabot notice names its recorded decision
    assert "dependabot[bot]" in run
    assert "admitted=true" in run and "admitted=false" in run


def test_eval_paths_watches_both_eval_workflows():
    import re

    pattern = re.search(r"grep -qE '([^']+)'", _eval_paths_run()).group(1)
    for path in (
        ".github/workflows/skill-evals.yml",
        ".github/workflows/skill-evals-federated.yml",
        "evals/harness/credentials.py",
    ):
        assert re.search(pattern, path), path
    assert not re.search(pattern, ".github/workflows/ci.yml")


def test_skill_evals_runs_only_when_relevant_and_admitted():
    cond = _load(CI)["jobs"]["skill-evals"]["if"]
    assert "needs.eval-paths.outputs.relevant == 'true'" in cond
    assert "needs.eval-paths.outputs.admitted == 'true'" in cond


def test_ci_complete_accepts_exactly_the_two_skip_reasons():
    gate = _load(CI)["jobs"]["ci-complete"]
    script = "\n".join(s.get("run", "") for s in gate["steps"])
    assert '"${{ needs.eval-paths.result }}" == "success"' in script
    assert "needs.eval-paths.outputs.relevant" in script
    assert "needs.eval-paths.outputs.admitted" in script
