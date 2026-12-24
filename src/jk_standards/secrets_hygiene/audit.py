"""The audit engine: compare declarations and the manifest with what GitHub holds.

Four findings:

- **stale** — a stored secret older than its maximum age. The repo's declared
  ``max_age_days`` governs; an undeclared name uses the manifest's default.
- **missing** — declared for a store that does not hold it.
- **unmanaged** — stored, but not declared by the repo for that store, or
  declared with no manifest entry to supply its value.
- **orphaned** — a manifest entry no audited repo holds or declares.

An archived repo is skipped with a note. A repo that cannot be read, or whose
config does not load, is noted and makes the result *incomplete*: it is neither
clean nor merely "has findings", so it takes the CLI's "could not run" code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol

import yaml

from jk_standards.config import SECRET_STORES, ConfigError, DeclaredSecret, load_config
from jk_standards.secrets_hygiene.discovery import Checkout
from jk_standards.secrets_hygiene.gh import GhError, SecretMeta
from jk_standards.secrets_hygiene.manifest import Manifest, ManifestError

FINDING_KINDS = ("stale", "missing", "unmanaged", "orphaned")


class SecretReader(Protocol):
    """The metadata reads the engine needs; `GhCli` in production, a fake in tests."""

    def is_archived(self, slug: str) -> bool:
        """Whether the repo is archived."""

    def list_secrets(self, slug: str, store: str) -> list[SecretMeta]:
        """The metadata of every secret in one of the repo's stores."""


@dataclass(frozen=True)
class StoredSecret:
    """One inventory row: a secret GitHub holds, where, and how old it is."""

    repo: str
    store: str
    name: str
    updated_at: datetime
    age_days: int


@dataclass(frozen=True)
class Finding:
    """One problem. ``repo`` and ``store`` are ``None`` for an orphaned manifest entry."""

    kind: str
    repo: str | None
    store: str | None
    name: str
    detail: str


@dataclass(frozen=True)
class Note:
    """Why a repo was left out of the findings."""

    repo: str
    message: str


@dataclass
class AuditResult:
    """Everything one audit learned; ``exit_code`` maps it to the CLI convention."""

    inventory: list[StoredSecret] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    incomplete: bool = False

    @property
    def exit_code(self) -> int:
        """0 clean, 1 findings, 2 incomplete — which wins over findings."""
        if self.incomplete:
            return 2
        return 1 if self.findings else 0


def _reject_ambiguity(checkouts: list[Checkout], manifest: Manifest) -> None:
    for checkout in checkouts:
        for name in sorted({e.name.upper() for e in manifest.entries}):
            ids = [e.id for e in manifest.entries_for(checkout.slug, name)]
            if len(ids) > 1:
                raise ManifestError(
                    f"{manifest.path}: entries {', '.join(ids)} all supply {name} to "
                    f"{checkout.slug} — scope them with repos:"
                )


def _declarations(checkout: Checkout) -> dict[str, DeclaredSecret] | None:
    """The repo's declared secrets by upper-cased name, or ``None`` if its config won't load."""
    try:
        cfg = load_config(checkout.path)
    except (ConfigError, yaml.YAMLError, OSError, ValueError, TypeError, AttributeError, KeyError):
        # The loader assumes well-formed sections, so another repo's malformed
        # file can surface as any of these. None may stop the other repos.
        return None
    return {d.name.upper(): d for d in cfg.secrets or []}


def audit(
    checkouts: list[Checkout], manifest: Manifest, gh: SecretReader, now: datetime
) -> AuditResult:
    """Audit ``checkouts`` against ``manifest`` using only the metadata ``gh`` reads."""
    _reject_ambiguity(checkouts, manifest)
    result = AuditResult()
    used: set[str] = set()  # ids of manifest entries some repo holds or declares
    unknown: list[str] = []  # slugs whose secrets or declarations we could not see

    for checkout in checkouts:
        slug = checkout.slug
        try:
            if gh.is_archived(slug):
                result.notes.append(Note(slug, "archived — skipped"))
                continue
            stored = [(s, m) for s in SECRET_STORES for m in gh.list_secrets(slug, s)]
        except GhError as e:
            result.notes.append(Note(slug, f"could not be read — {e}"))
            unknown.append(slug)
            continue

        for store, meta in stored:
            age = (now - meta.updated_at).days
            result.inventory.append(StoredSecret(slug, store, meta.name, meta.updated_at, age))

        declared = _declarations(checkout)
        if declared is None:
            # The loader's message can quote the file, so it is not repeated here.
            message = "jk-standards.yaml does not load — run a check in that repo for the reason"
            result.notes.append(Note(slug, message))
            unknown.append(slug)
            continue

        present = {(store, meta.name.upper()) for store, meta in stored}
        for name in {n for _, n in present} | set(declared):
            used.update(e.id for e in manifest.entries_for(slug, name))

        for store, meta in stored:
            declaration = declared.get(meta.name.upper())
            max_age = declaration.max_age_days if declaration else manifest.default_max_age_days
            age = now - meta.updated_at
            if max_age is not None and age > timedelta(days=max_age):
                detail = f"{age.days} days old, maximum {max_age}"
                result.findings.append(Finding("stale", slug, store, meta.name, detail))
            if declaration is None or store not in declaration.stores:
                result.findings.append(Finding("unmanaged", slug, store, meta.name, "undeclared"))
            elif not manifest.entries_for(slug, meta.name):
                detail = "no manifest entry"
                result.findings.append(Finding("unmanaged", slug, store, meta.name, detail))

        for key, declaration in declared.items():
            for store in declaration.stores:
                if (store, key) not in present:
                    detail = "declared but not in the store"
                    finding = Finding("missing", slug, store, declaration.name, detail)
                    result.findings.append(finding)

    result.incomplete = bool(unknown)
    for entry in manifest.entries:
        # An entry that could belong to a repo we could not see is not provably orphaned.
        if entry.id in used or any(entry.covers(slug) for slug in unknown):
            continue
        detail = f"manifest entry {entry.id} matches no audited repo"
        result.findings.append(Finding("orphaned", None, None, entry.name, detail))
    result.findings.sort(key=lambda f: FINDING_KINDS.index(f.kind))
    return result
