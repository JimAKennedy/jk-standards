"""Anthropic credential selection for the eval suite: API key or WIF.

Two modes, chosen from the environment:

  - **wif** — Workload Identity Federation. Chosen when the federation rule
    and organization IDs are set *and* the runner can mint a GitHub Actions
    OIDC token (`ACTIONS_ID_TOKEN_REQUEST_URL`/`_TOKEN`, present only in a
    job granted `id-token: write`). The SDK exchanges a GitHub token for a
    short-lived Anthropic access token; nothing long-lived is stored.
  - **key** — `ANTHROPIC_API_KEY`, as before. `ANTHROPIC_WORKSPACE_ID`, when
    set, is sent as the `anthropic-workspace-id` header for org-level keys.

WIF wins when both are configured: the SDK prefers an explicit key over
federation, so a stray key would otherwise shadow WIF silently.

Anthropic accepts each GitHub token only once (its `jti` claim), and a
GitHub token lives about five minutes. The identity-token provider therefore
fetches a fresh token on every call; the SDK calls it once per exchange and
caches the resulting access token. Under WIF no workspace header is sent:
the SDK documents per-request workspace selection as unsupported for
federation tokens — the rule's single workspace applies.

Neither the GitHub token, the request bearer, nor an API key ever appears in
anything this module prints or raises.

`anthropic` is imported lazily: it lives in the `[eval]` extra, and the
offline test matrix imports this module without it.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable, Mapping

AUDIENCE = "https://api.anthropic.com"

_FED_RULE = "ANTHROPIC_FEDERATION_RULE_ID"
_FED_ORG = "ANTHROPIC_ORGANIZATION_ID"
_FED_SVAC = "ANTHROPIC_SERVICE_ACCOUNT_ID"
_GH_URL = "ACTIONS_ID_TOKEN_REQUEST_URL"
_GH_BEARER = "ACTIONS_ID_TOKEN_REQUEST_TOKEN"
_KEY = "ANTHROPIC_API_KEY"
_WORKSPACE = "ANTHROPIC_WORKSPACE_ID"

Fetch = Callable[[str, dict], bytes]


def credential_mode(environ: Mapping[str, str]) -> str | None:
    """Return "wif", "key", or None when no usable credential is configured."""
    if all(environ.get(k) for k in (_FED_RULE, _FED_ORG, _GH_URL, _GH_BEARER)):
        return "wif"
    if environ.get(_KEY):
        return "key"
    return None


def describe_mode(environ: Mapping[str, str]) -> str:
    """One log line naming the mode — names only, never a value."""
    mode = credential_mode(environ)
    if mode == "wif":
        return "skill-evals credential mode: wif (GitHub OIDC → Anthropic federation rule)"
    if mode == "key":
        return "skill-evals credential mode: key (ANTHROPIC_API_KEY)"
    return "skill-evals credential mode: none"


def _urllib_fetch(url: str, headers: dict) -> bytes:
    req = urllib.request.Request(url, headers=headers)  # noqa: S310 — runner-provided https URL
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
        return resp.read()


def identity_token_provider(
    environ: Mapping[str, str], fetch: Fetch | None = None
) -> Callable[[], str]:
    """Return a callable that fetches a *fresh* GitHub OIDC token per call."""
    url = f"{environ[_GH_URL]}&audience={AUDIENCE}"
    bearer = environ[_GH_BEARER]
    do_fetch = fetch or _urllib_fetch

    def provide() -> str:
        raw = do_fetch(url, {"Authorization": f"Bearer {bearer}"})
        try:
            body = json.loads(raw)
        except ValueError:
            raise RuntimeError("GitHub OIDC token endpoint returned a non-JSON response") from None
        if isinstance(body, dict) and isinstance(body.get("value"), str):
            return body["value"]
        message = body.get("message") if isinstance(body, dict) else None
        detail = f": {message}" if isinstance(message, str) else ""
        raise RuntimeError(f"GitHub OIDC token endpoint issued no token{detail}")

    return provide


def client_from_env(environ: Mapping[str, str] | None = None, fetch: Fetch | None = None):
    """Build the Anthropic client for whichever credential mode applies."""
    import os

    env = os.environ if environ is None else environ
    mode = credential_mode(env)
    if mode is None:
        raise RuntimeError(
            "no Anthropic credential: set ANTHROPIC_API_KEY, or run in a GitHub Actions "
            "job with id-token: write plus ANTHROPIC_FEDERATION_RULE_ID and "
            "ANTHROPIC_ORGANIZATION_ID"
        )

    import anthropic  # the [eval] extra; imported only once a client is really needed

    if mode == "wif":
        from anthropic.lib.credentials import WorkloadIdentityCredentials

        creds = WorkloadIdentityCredentials(
            identity_token_provider=identity_token_provider(env, fetch),
            federation_rule_id=env[_FED_RULE],
            organization_id=env[_FED_ORG],
            service_account_id=env.get(_FED_SVAC) or None,
        )
        return anthropic.Anthropic(credentials=creds)
    headers = {}  # key mode
    if env.get(_WORKSPACE):
        headers["anthropic-workspace-id"] = env[_WORKSPACE]
    return anthropic.Anthropic(api_key=env[_KEY], default_headers=headers or None)
