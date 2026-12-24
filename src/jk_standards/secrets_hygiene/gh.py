"""The `gh` adapter: reads secret metadata, and can do nothing else.

GitHub never returns a stored secret's value, and this adapter has no write
path either: its only commands are ``gh secret list``, ``gh api user`` and
``gh api repos/<slug>``. The runner is injectable so tests never reach the
network.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from jk_standards.config import SECRET_STORES

Runner = Callable[[list[str]], "subprocess.CompletedProcess[str]"]


class GhError(Exception):
    """`gh` is missing, failed, or answered with something unexpected."""


@dataclass(frozen=True)
class SecretMeta:
    """What GitHub discloses about a stored secret: its name and when it was last set."""

    name: str
    updated_at: datetime


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False)


class GhCli:
    """Metadata reads through the operator's own `gh` sign-in."""

    def __init__(self, runner: Runner = _run) -> None:
        self._runner = runner

    def _call(self, *args: str) -> str:
        what = " ".join(["gh", *args[:2]])
        try:
            result = self._runner(["gh", *args])
        except OSError as e:
            raise GhError(f"cannot run gh ({type(e).__name__}) — is it installed?") from e
        if result.returncode != 0:
            lines = result.stderr.strip().splitlines()
            raise GhError(f"{what}: {lines[0] if lines else f'exit {result.returncode}'}")
        return result.stdout

    def list_secrets(self, slug: str, store: str) -> list[SecretMeta]:
        """Names and last-set times of the secrets in one of a repo's stores."""
        if store not in SECRET_STORES:
            raise ValueError(f"unknown secret store {store!r}")
        args = ["secret", "list", "-R", slug, "--json", "name,updatedAt"]
        if store == "dependabot":
            args += ["--app", "dependabot"]
        out = self._call(*args)
        try:
            items = json.loads(out)
            # `{}` would iterate as empty and read as "this store holds nothing".
            if not isinstance(items, list):
                raise TypeError("expected a list")
            return [
                SecretMeta(name=item["name"], updated_at=datetime.fromisoformat(item["updatedAt"]))
                for item in items
            ]
        except (ValueError, KeyError, TypeError) as e:
            raise GhError(f"gh secret list: unexpected output for {slug}") from e

    def is_archived(self, slug: str) -> bool:
        """Whether the repo is archived (its secrets can no longer be used by a run)."""
        out = self._call("api", f"repos/{slug}", "--jq", ".archived").strip()
        if out not in ("true", "false"):
            raise GhError(f"gh api: unexpected output for {slug}")
        return out == "true"

    def login(self) -> str:
        """The login `gh` is signed in as."""
        login = self._call("api", "user", "--jq", ".login").strip()
        if not login:
            raise GhError("gh api user: unexpected output (no login)")
        return login
