"""Offline tests for the evals/harness package (no API key, no network).

The harness lives outside the shipped package (evals/harness) so the
check-registry boundaries stay untouched; these tests import it via a
sys.path entry and mock the Anthropic client at the harness's own seam.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "evals"))

from harness import config as hconfig  # noqa: E402
from harness import corpus as hcorpus  # noqa: E402
from harness import results as hresults  # noqa: E402
from harness import runner as hrunner  # noqa: E402

# judge imports deepeval, which only the [eval] extra installs — CI's
# LLM-free matrix must still collect this module, so the judge tests skip
# there instead of breaking collection.

CONFIG_BLOCK = """\
# region:skill-evals-config
skill_evals:
  agent_model: claude-sonnet-5
  judge_model: claude-sonnet-5
  runs: 3
  default_threshold: 0.6
  max_output_tokens: 1500
  max_cases: 40
# endregion:skill-evals-config
"""


def _repo(tmp_path: Path, *, cases: dict[str, str] | None = None) -> Path:
    (tmp_path / "jk-standards.yaml").write_text(CONFIG_BLOCK, encoding="utf-8")
    skill = tmp_path / "skills/versioned-state-serialization/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: versioned-state-serialization\ndescription: Use when x.\n---\n\nWrite a version tag first.\n",
        encoding="utf-8",
    )
    for name, body in (cases or {}).items():
        case = tmp_path / "evals/cases" / name / "case.yaml"
        case.parent.mkdir(parents=True)
        case.write_text(body, encoding="utf-8")
    return tmp_path


GOOD_CASE = """\
skill: versioned-state-serialization
prompt: Serialize a preset struct to bytes and read it back.
rubric:
  - Writes a version tag before any payload bytes
  - Branches on the tag when reading
"""


def test_config_reads_region(tmp_path):
    cfg = hconfig.load_config(_repo(tmp_path))
    assert cfg.agent_model == "claude-sonnet-5"
    assert cfg.judge_model == "claude-sonnet-5"
    assert cfg.runs == 3
    assert cfg.default_threshold == 0.6
    assert cfg.max_output_tokens == 1500
    assert cfg.max_cases == 40


def test_corpus_loads_cases(tmp_path):
    root = _repo(tmp_path, cases={"vss-basic": GOOD_CASE})
    cfg = hconfig.load_config(root)
    cases = hcorpus.load_corpus(root, cfg)
    assert len(cases) == 1
    c = cases[0]
    assert c.skill == "versioned-state-serialization"
    assert "version tag" in c.rubric[0]
    assert c.threshold == 0.6  # default applied


def test_corpus_rejects_unknown_skill(tmp_path):
    bad = GOOD_CASE.replace("versioned-state-serialization", "no-such-skill")
    root = _repo(tmp_path, cases={"bad": bad})
    cfg = hconfig.load_config(root)
    with pytest.raises(hcorpus.CorpusError):
        hcorpus.load_corpus(root, cfg)


def test_arm_construction(tmp_path):
    root = _repo(tmp_path, cases={"vss-basic": GOOD_CASE})
    cfg = hconfig.load_config(root)
    (case,) = hcorpus.load_corpus(root, cfg)
    arms = hrunner.build_arms(case, root)
    assert set(arms) == {"with", "without"}
    assert "Write a version tag first." in arms["with"]
    assert "Write a version tag first." not in (arms["without"] or "")
    # both arms share the same user prompt (carried on the case)
    assert case.prompt.startswith("Serialize")


class _FakeMessages:
    def __init__(self, log: list) -> None:
        self._log = log

    def create(self, **kwargs):
        self._log.append(kwargs)

        class _Block:
            text = "fake completion"

        class _Usage:
            input_tokens = 10
            output_tokens = 5

        class _Resp:
            content = [_Block()]
            usage = _Usage()

        return _Resp()


class _FakeClient:
    def __init__(self) -> None:
        self.calls: list = []
        self.messages = _FakeMessages(self.calls)


def test_runner_respects_budget_caps(tmp_path):
    root = _repo(tmp_path, cases={"vss-basic": GOOD_CASE})
    cfg = hconfig.load_config(root)
    (case,) = hcorpus.load_corpus(root, cfg)
    client = _FakeClient()
    out = hrunner.run_case(client, case, cfg, root)
    assert all(k["max_tokens"] == 1500 for k in client.calls)
    # runs per arm, two arms
    assert len(client.calls) == cfg.runs * 2
    assert out.usage.input_tokens > 0

    # suite cap: more cases than max_cases aborts before any call
    small = hconfig.EvalConfig(**{**cfg.__dict__, "max_cases": 0})
    with pytest.raises(hrunner.BudgetError):
        hrunner.check_suite_budget([case], small)


def test_results_record_provenance_and_median(tmp_path):
    root = _repo(tmp_path)
    cfg = hconfig.load_config(root)
    path = tmp_path / "results.json"
    hresults.write_results(
        path,
        cfg,
        cases=[{"name": "vss-basic", "scores": [0.5, 0.9, 0.7], "threshold": 0.6}],
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    prov = data["provenance"]
    assert prov["agent_model"] == "claude-sonnet-5"
    assert prov["judge_model"] == "claude-sonnet-5"
    assert prov["runs"] == 3
    assert prov["default_threshold"] == 0.6
    assert data["cases"][0]["median"] == 0.7


def test_judge_uses_anthropic_only():
    hjudge = pytest.importorskip(
        "harness.judge",
        reason="deepeval ([eval] extra) not installed",
        exc_type=ImportError,
    )
    client = _FakeClient()
    j = hjudge.AnthropicJudge(client, model="claude-sonnet-5")
    assert j.generate("rate this") == "fake completion"
    # schema path: a valid-JSON reply comes back as a validated instance
    from pydantic import BaseModel

    class Verdict(BaseModel):
        score: float
        reason: str

    class _JsonMessages(_FakeMessages):
        def create(self, **kwargs):
            resp = super().create(**kwargs)
            resp.content[0].text = '{"score": 0.8, "reason": "ok"}'
            return resp

    jc = _FakeClient()
    jc.messages = _JsonMessages(jc.calls)
    v = hjudge.AnthropicJudge(jc, model="m").generate("rate", schema=Verdict)
    assert isinstance(v, Verdict) and v.score == 0.8
    assert j.get_model_name() == "claude-sonnet-5"


def test_no_harness_module_references_openai():
    # the no-OpenAI DoD, made greppable — by path, so it needs no imports
    for src in sorted((REPO / "evals" / "harness").glob("*.py")):
        assert "OPENAI" not in src.read_text(encoding="utf-8").upper(), src.name


def test_runner_substitutes_sentinel_for_empty_text(tmp_path):
    root = _repo(tmp_path, cases={"vss-basic": GOOD_CASE})
    cfg = hconfig.load_config(root)
    (case,) = hcorpus.load_corpus(root, cfg)

    class _EmptyMessages(_FakeMessages):
        def create(self, **kwargs):
            resp = super().create(**kwargs)
            resp.content[0].text = ""
            return resp

    client = _FakeClient()
    client.messages = _EmptyMessages(client.calls)
    out = hrunner.run_case(client, case, cfg, tmp_path and root)
    assert all(
        o == "[no output produced within the token budget]"
        for arm in out.outputs.values()
        for o in arm
    )


def test_corpus_require_lift_flag(tmp_path):
    flagged = GOOD_CASE + "require_lift: false\nrequire_lift_reason: ceiling-prone\n"
    root = _repo(tmp_path, cases={"flagged": flagged})
    cfg = hconfig.load_config(root)
    (case,) = hcorpus.load_corpus(root, cfg)
    assert case.require_lift is False
    assert "ceiling" in case.require_lift_reason


def test_corpus_require_lift_false_needs_reason(tmp_path):
    bad = GOOD_CASE + "require_lift: false\n"
    root = _repo(tmp_path, cases={"bad": bad})
    cfg = hconfig.load_config(root)
    with pytest.raises(hcorpus.CorpusError):
        hcorpus.load_corpus(root, cfg)


# --- credential selection (secrets-hygiene M002/S02, R2) -------------------

from harness import credentials as hcreds  # noqa: E402

WIF_ENV = {
    "ANTHROPIC_FEDERATION_RULE_ID": "fdrl_test",
    "ANTHROPIC_ORGANIZATION_ID": "00000000-0000-0000-0000-000000000000",
    "ACTIONS_ID_TOKEN_REQUEST_URL": "https://example.invalid/token?x=1",
    "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "request-bearer-not-a-real-token",
}
FAKE_JWT = "aaaa.bbbb.cccc"


def test_credential_mode_precedence():
    assert hcreds.credential_mode({}) is None
    assert hcreds.credential_mode({"ANTHROPIC_API_KEY": "k"}) == "key"
    assert hcreds.credential_mode(WIF_ENV) == "wif"
    # federation wins when complete: the federated workflow never passes a key,
    # but a local shell might hold both, and WIF must not be silently shadowed
    assert hcreds.credential_mode({**WIF_ENV, "ANTHROPIC_API_KEY": "k"}) == "wif"
    # incomplete federation config is not WIF
    partial = {k: v for k, v in WIF_ENV.items() if k != "ACTIONS_ID_TOKEN_REQUEST_URL"}
    assert hcreds.credential_mode(partial) is None
    assert hcreds.credential_mode({**partial, "ANTHROPIC_API_KEY": "k"}) == "key"


def test_identity_token_fetched_fresh_on_every_call():
    calls = []

    def fetch(url, headers):
        calls.append((url, headers))
        return json.dumps({"value": FAKE_JWT}).encode()

    provider = hcreds.identity_token_provider(WIF_ENV, fetch=fetch)
    assert provider() == FAKE_JWT
    assert provider() == FAKE_JWT
    assert len(calls) == 2  # one GitHub token per exchange: jti is single-use
    url, headers = calls[0]
    assert url == WIF_ENV["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=https://api.anthropic.com"
    assert headers["Authorization"] == "Bearer " + WIF_ENV["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]


@pytest.mark.parametrize(
    "body",
    [b'{"message": "denied"}', b"not json", b'{"value": 7}'],
    ids=["error-object", "not-json", "non-string-value"],
)
def test_identity_token_errors_never_echo_secrets(body):
    provider = hcreds.identity_token_provider(WIF_ENV, fetch=lambda url, headers: body)
    with pytest.raises(RuntimeError) as exc:
        provider()
    msg = str(exc.value)
    assert WIF_ENV["ACTIONS_ID_TOKEN_REQUEST_TOKEN"] not in msg
    if body == b"not json":
        assert "not json" not in msg  # an unparseable body is never echoed


def test_wif_client_sends_no_workspace_header(monkeypatch):
    pytest.importorskip("anthropic", reason="anthropic ([eval] extra) not installed")
    for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    env = {
        **WIF_ENV,
        "ANTHROPIC_WORKSPACE_ID": "wrkspc_ignored",
        "ANTHROPIC_SERVICE_ACCOUNT_ID": "svac_x",
    }
    client = hcreds.client_from_env(env, fetch=lambda url, headers: b"{}")
    from anthropic.lib.credentials import WorkloadIdentityCredentials

    assert isinstance(client.credentials, WorkloadIdentityCredentials)
    assert "anthropic-workspace-id" not in client.default_headers
    assert client.api_key is None


def test_key_client_keeps_workspace_header():
    pytest.importorskip("anthropic", reason="anthropic ([eval] extra) not installed")
    env = {"ANTHROPIC_API_KEY": "sk-test-not-real", "ANTHROPIC_WORKSPACE_ID": "wrkspc_1"}
    client = hcreds.client_from_env(env)
    assert client.default_headers["anthropic-workspace-id"] == "wrkspc_1"
    assert client.credentials is None
    no_ws = hcreds.client_from_env({"ANTHROPIC_API_KEY": "sk-test-not-real"})
    assert "anthropic-workspace-id" not in no_ws.default_headers


def test_client_from_env_requires_a_credential():
    with pytest.raises(RuntimeError, match="no Anthropic credential"):
        hcreds.client_from_env({})


def test_describe_mode_names_mode_without_values():
    line = hcreds.describe_mode(WIF_ENV)
    assert "credential mode: wif" in line
    for value in WIF_ENV.values():
        assert value not in line
    assert "credential mode: key" in hcreds.describe_mode({"ANTHROPIC_API_KEY": "sk-x"})
    assert "sk-x" not in hcreds.describe_mode({"ANTHROPIC_API_KEY": "sk-x"})
