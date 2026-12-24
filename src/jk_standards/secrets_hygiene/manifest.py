"""The operator's secrets manifest: names and keychain references, never values.

The manifest lives outside every repo (default
``~/.config/jk-standards/secrets.yaml``, overridable by ``--manifest`` or
``JK_SECRETS_MANIFEST``) because a cross-repo inventory is operator-private.
It carries only value-level data: per entry, the keychain item that holds the
value, and the providers that check and mint it. Which repos and stores need a
secret comes from each repo's own `secrets:` declaration.

An entry is matched to a repo's declared secret by ``name`` (which defaults to
the entry's ``id``). An optional ``repos:`` list scopes an entry to named
repos, so one name can hold different values in different repos: two entries,
each scoped. Two entries matching the same repo and name is ambiguous, and the
audit treats it as a configuration error.

Validation is strict: unknown keys are rejected at every level, and a key
that looks like it holds a value (``value``, ``secret``, ``password``,
``token``) is rejected by name. No error repeats anything else that was
written: a value pasted into the wrong field must not reach the terminal, so
messages name the file, the field and the rule, never the offending text.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_MANIFEST = Path.home() / ".config" / "jk-standards" / "secrets.yaml"
MANIFEST_ENV = "JK_SECRETS_MANIFEST"
CHECK_PROVIDERS = ("anthropic", "openrouter", "github-token")
MINT_PROVIDERS = ("manual",)
DEFAULT_MAX_AGE_DAYS = 90

_VALUE_KEYS = {"value", "secret", "password", "token"}
_TOP_KEYS = {"version", "owner", "repos_root", "default_max_age_days", "secrets"}
_ENTRY_KEYS = {"id", "name", "repos", "keychain", "check", "mint"}
_KEYCHAIN_KEYS = {"service", "account"}
_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class ManifestError(Exception):
    pass


@dataclass(frozen=True)
class KeychainRef:
    service: str
    account: str


@dataclass
class ManifestEntry:
    id: str
    name: str
    keychain: KeychainRef
    repos: list[str] | None = None  # owner/name slugs; None = every repo
    check: str | None = None
    mint: str | None = None

    def covers(self, repo: str) -> bool:
        """Whether the entry's scope includes ``repo``; GitHub slugs ignore case."""
        return self.repos is None or repo.lower() in {r.lower() for r in self.repos}


@dataclass
class Manifest:
    path: Path
    exists: bool = False
    version: int = 1
    owner: str | None = None
    repos_root: Path | None = None
    default_max_age_days: int = DEFAULT_MAX_AGE_DAYS
    entries: list[ManifestEntry] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.entries is None:
            self.entries = []

    def entries_for(self, repo: str, name: str) -> list[ManifestEntry]:
        """Every entry that supplies ``name`` to ``repo`` (an owner/name slug).

        Names compare case-insensitively: GitHub stores them upper-cased.
        """
        return [e for e in self.entries if e.name.upper() == name.upper() and e.covers(repo)]


def manifest_path(flag: Path | None, environ: Mapping[str, str] | None = None) -> Path:
    """Resolve the manifest location: the flag, then the environment, then the default."""
    env = os.environ if environ is None else environ
    if flag is not None:
        return flag
    if env.get(MANIFEST_ENV):
        return Path(env[MANIFEST_ENV]).expanduser()
    return DEFAULT_MANIFEST


def _check_keys(mapping: dict, allowed: set[str], context: str) -> None:
    for position, key in enumerate(mapping, start=1):
        if str(key).lower() in _VALUE_KEYS:
            raise ManifestError(
                f"{context}: key {str(key).lower()!r} is not allowed — the manifest holds names "
                "and keychain references, never values"
            )
        if key not in allowed:
            raise ManifestError(
                f"{context}: key number {position} is unknown "
                f"(expected one of {', '.join(sorted(allowed))})"
            )


def _str(mapping: dict, key: str, context: str) -> str:
    if key not in mapping:
        raise ManifestError(f"{context}: missing required key {key!r}")
    value = mapping[key]
    if not isinstance(value, str) or not value:
        raise ManifestError(f"{context}: {key!r} must be a non-empty string")
    return value


def _positive_int(value: object, context: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ManifestError(f"{context} must be a positive int")
    return value


def _slug(repo: object, owner: str | None, context: str) -> str:
    if not isinstance(repo, str) or not repo:
        raise ManifestError(f"{context}: repos entries must be non-empty strings")
    if "/" in repo:
        return repo
    if owner is None:
        raise ManifestError(
            f"{context}: a repos entry has no owner — write owner/name or set the top-level owner"
        )
    return f"{owner}/{repo}"


def load_manifest(path: Path) -> Manifest:
    """Load and validate the manifest at ``path``; a missing file is an empty manifest."""
    if not path.exists():
        return Manifest(path=path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ManifestError(f"{path}: not valid YAML ({type(e).__name__})") from None
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ManifestError(f"{path}: top level must be a mapping")
    _check_keys(data, _TOP_KEYS, str(path))

    version = data.get("version", 1)
    if version != 1:
        raise ManifestError(f"{path}: unsupported version (expected 1)")
    owner = data.get("owner")
    if owner is not None and (not isinstance(owner, str) or not owner):
        raise ManifestError(f"{path}: owner must be a non-empty string")
    repos_root = data.get("repos_root")
    if repos_root is not None:
        if not isinstance(repos_root, str) or not repos_root:
            raise ManifestError(f"{path}: repos_root must be a non-empty string")
        repos_root = Path(repos_root).expanduser()
    default_age = _positive_int(
        data.get("default_max_age_days", DEFAULT_MAX_AGE_DAYS), f"{path}: default_max_age_days"
    )

    raw_entries = data.get("secrets", [])
    if raw_entries is None:
        raw_entries = []
    if not isinstance(raw_entries, list):
        raise ManifestError(f"{path}: secrets must be a list")
    entries: list[ManifestEntry] = []
    seen: set[str] = set()
    for i, raw in enumerate(raw_entries):
        context = f"{path}: secrets[{i}]"
        if not isinstance(raw, dict):
            raise ManifestError(f"{context} must be a mapping")
        _check_keys(raw, _ENTRY_KEYS, context)
        entry_id = _str(raw, "id", context)
        if entry_id in seen:
            raise ManifestError(f"{context}: duplicate id")
        seen.add(entry_id)
        name = raw.get("name", entry_id)
        if not isinstance(name, str) or not _NAME_RE.match(name):
            raise ManifestError(f"{context}: 'name' (default: 'id') is not a valid secret name")
        keychain = raw.get("keychain")
        if not isinstance(keychain, dict):
            raise ManifestError(f"{context}: missing required mapping 'keychain'")
        _check_keys(keychain, _KEYCHAIN_KEYS, f"{context}.keychain")
        ref = KeychainRef(
            service=_str(keychain, "service", f"{context}.keychain"),
            account=_str(keychain, "account", f"{context}.keychain"),
        )
        repos = raw.get("repos")
        if repos is not None:
            if not isinstance(repos, list):
                raise ManifestError(f"{context}: repos must be a list")
            repos = [_slug(r, owner, context) for r in repos]
        check = raw.get("check")
        if check is not None and check not in CHECK_PROVIDERS:
            raise ManifestError(
                f"{context}: unknown check provider (expected one of {', '.join(CHECK_PROVIDERS)})"
            )
        mint = raw.get("mint")
        if mint is not None and mint not in MINT_PROVIDERS:
            raise ManifestError(
                f"{context}: unknown mint provider (expected one of {', '.join(MINT_PROVIDERS)})"
            )
        entries.append(
            ManifestEntry(id=entry_id, name=name, keychain=ref, repos=repos, check=check, mint=mint)
        )
    return Manifest(
        path=path,
        exists=True,
        version=1,
        owner=owner,
        repos_root=repos_root,
        default_max_age_days=default_age,
        entries=entries,
    )
