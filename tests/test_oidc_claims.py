"""Tests for the `jk-standards oidc-claims` decoder (secrets-hygiene M001/S01).

The guarantee under test is negative: whatever reaches stdout/stderr, the
token itself — whole or any of its three segments — never does.
"""

import base64
import io
import json

import pytest

from jk_standards import oidc_claims
from jk_standards.cli import main as cli_main

CLAIMS = {
    "sub": "repo:o/r:ref:refs/heads/main",
    "repository": "o/r",
    "aud": "https://api.anthropic.com",
    "actor": "someone",
}


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _jwt(claims: dict) -> str:
    header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    payload = _b64url(json.dumps(claims).encode())
    signature = _b64url(b"fake-signature-bytes")
    return f"{header}.{payload}.{signature}"


def _run(monkeypatch, capsys, stdin: str) -> tuple[int, str]:
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    rc = oidc_claims.main([])
    captured = capsys.readouterr()
    return rc, captured.out + captured.err


def test_decodes_raw_jwt_claims(monkeypatch, capsys):
    rc, out = _run(monkeypatch, capsys, _jwt(CLAIMS) + "\n")
    assert rc == 0
    assert '"repository": "o/r"' in out
    assert '"sub":' in out


def test_decodes_token_endpoint_response(monkeypatch, capsys):
    rc, out = _run(monkeypatch, capsys, json.dumps({"value": _jwt(CLAIMS)}))
    assert rc == 0
    assert '"aud": "https://api.anthropic.com"' in out


@pytest.mark.parametrize("wrap", [False, True], ids=["raw", "endpoint-json"])
def test_never_prints_token_or_segments(monkeypatch, capsys, wrap):
    token = _jwt(CLAIMS)
    stdin = json.dumps({"value": token}) if wrap else token
    rc, out = _run(monkeypatch, capsys, stdin)
    assert rc == 0
    header, payload, signature = token.split(".")
    for secret in (token, header, payload, signature):
        assert secret not in out


def test_error_response_reports_and_returns_1(monkeypatch, capsys):
    msg = "Unable to get ACTIONS_ID_TOKEN_REQUEST_URL"
    rc, out = _run(monkeypatch, capsys, json.dumps({"message": msg}))
    assert rc == 1
    assert "no token issued" in out
    assert msg in out


def test_error_response_without_message(monkeypatch, capsys):
    rc, out = _run(monkeypatch, capsys, json.dumps({"error": "x"}))
    assert rc == 1
    assert "no value in response" in out


@pytest.mark.parametrize("bad", ["not.a-jwt", "a.b", "", "x.!!!.y"])
def test_malformed_input_returns_2_without_echo(monkeypatch, capsys, bad):
    rc, out = _run(monkeypatch, capsys, bad)
    assert rc == 2
    assert "malformed token input" in out
    if bad:
        assert bad not in out


def test_claims_sorted_and_header_present(monkeypatch, capsys):
    rc, out = _run(monkeypatch, capsys, _jwt(CLAIMS))
    assert rc == 0
    lines = out.splitlines()
    assert lines[0].startswith("OIDC claims (decoded payload only")
    body = json.loads("\n".join(lines[1:]))
    assert list(body) == sorted(CLAIMS)
    assert out.index('"actor"') < out.index('"sub"')


def test_decode_claims_raises_value_error_on_bad_payload():
    with pytest.raises(ValueError):
        oidc_claims.decode_claims("a.b")
    with pytest.raises(ValueError):
        oidc_claims.decode_claims(f"h.{_b64url(b'not json')}.s")
    with pytest.raises(ValueError):
        oidc_claims.decode_claims(f"h.{_b64url(b'[1, 2]')}.s")


def test_cli_dispatches_oidc_claims_verb(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(_jwt(CLAIMS)))
    assert cli_main(["oidc-claims"]) == 0
    assert '"repository": "o/r"' in capsys.readouterr().out
