"""Decode a GitHub Actions OIDC token and print its claims — never the token.

Federation rules (Anthropic Workload Identity Federation, cloud OIDC trust
policies) match on the claims GitHub puts in a run's identity token: `sub`,
`repository_id`, `ref`, `event_name`, `actor`. Documentation examples of those
claims go stale — GitHub changed the default `sub` format for repositories
created after 2026-07-15 — so a rule should be written against claims observed
on real runs. This module is the decoding half of the `oidc-claims.yml`
reusable workflow that does the observing.

Two guarantees, both tested:

  - **Diagnostic only.** The signature is not verified. Nothing here decides
    whether a token is trustworthy; it shows what a token says.
  - **The token is never printed.** Only the decoded payload reaches stdout.
    The compact token, and each of its three base64url segments, never appear
    in any output — including on malformed input, which is reported without
    being echoed.

Input on stdin is either a raw compact JWT or the JSON body GitHub's token
endpoint returns (`{"value": "<jwt>", ...}`), so a workflow can pipe `curl`
straight in without holding the token in a shell variable.

Exit codes: 0 claims decoded; 1 the token endpoint returned an error object
(reported — "no token issued" is a finding, not a fault); 2 malformed input.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import sys

HEADER = "OIDC claims (decoded payload only — the token itself is never printed):"


def decode_claims(token: str) -> dict:
    """Return the payload claims of a compact JWT, without verifying it.

    Raises `ValueError` unless *token* has exactly three dot-separated
    segments whose middle one is base64url-encoded JSON describing an object.
    The error message never contains any part of *token*.
    """
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("expected three dot-separated segments")
    payload = parts[1]
    try:
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        claims = json.loads(raw)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("payload is not base64url-encoded JSON") from exc
    if not isinstance(claims, dict):
        raise ValueError("payload is not a JSON object")
    return claims


def _token_from_stdin(text: str) -> tuple[str | None, str | None]:
    """Split stdin into (token, error_message); exactly one is non-None.

    A JSON object with a string `value` is a token-endpoint response; a JSON
    object without one is a token-endpoint error. Anything else is taken to
    be a raw compact JWT.
    """
    stripped = text.strip()
    try:
        body = json.loads(stripped)
    except ValueError:
        return stripped, None
    if isinstance(body, dict):
        value = body.get("value")
        if isinstance(value, str):
            return value.strip(), None
        message = body.get("message")
        return None, message if isinstance(message, str) else "no value in response"
    return stripped, None


def main(argv: list[str] | None = None) -> int:
    """Entry point for `jk-standards oidc-claims`: decode stdin, print claims."""
    parser = argparse.ArgumentParser(
        prog="jk-standards oidc-claims",
        description="Decode a GitHub Actions OIDC token (raw JWT or token-endpoint "
        "JSON) from stdin and print its claims. The token is never printed.",
    )
    parser.parse_args(argv)

    token, error = _token_from_stdin(sys.stdin.read())
    if error is not None:
        print(f"oidc-claims: no token issued — {error}")
        return 1
    try:
        claims = decode_claims(token or "")
    except ValueError:
        print("oidc-claims: malformed token input", file=sys.stderr)
        return 2
    print(HEADER)
    print(json.dumps(claims, indent=2, sort_keys=True))
    return 0
