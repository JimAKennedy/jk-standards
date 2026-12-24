"""The `jk-standards secrets` verb. `audit` is its only action so far.

Output is limited to repository slugs, stores, secret names, dates and fixed
labels. Exit codes follow the CLI: 0 clean, 1 findings, 2 when the audit could
not run or could not see everything it was asked to cover.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from jk_standards.secrets_hygiene.audit import FINDING_KINDS, AuditResult, audit
from jk_standards.secrets_hygiene.discovery import discover
from jk_standards.secrets_hygiene.gh import GhCli, GhError
from jk_standards.secrets_hygiene.manifest import ManifestError, load_manifest, manifest_path


def _now() -> datetime:
    return datetime.now(UTC)


def _counts(result: AuditResult) -> dict[str, int]:
    by_kind = Counter(f.kind for f in result.findings)
    return {kind: by_kind[kind] for kind in FINDING_KINDS}


def _table(rows: list[tuple[str, ...]]) -> list[str]:
    if not rows:
        return []
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return [
        "  ".join(c.ljust(w) for c, w in zip(row, widths, strict=True)).rstrip() for row in rows
    ]


def _print_text(result: AuditResult, repo_count: int) -> None:
    if result.inventory:
        rows = [("repo", "store", "name", "updated", "age")]
        rows += [
            (s.repo, s.store, s.name, s.updated_at.date().isoformat(), f"{s.age_days}d")
            for s in result.inventory
        ]
        print("\n".join(_table(rows)), end="\n\n")
    if result.findings:
        findings = [
            (f.kind, f.repo or "-", f.store or "-", f.name, f.detail) for f in result.findings
        ]
        print("\n".join(_table(findings)), end="\n\n")
    for note in result.notes:
        print(f"note: {note.repo}: {note.message}")
    counts = ", ".join(f"{n} {kind}" for kind, n in _counts(result).items())
    print(
        f"secrets audit: {repo_count} repo(s), {len(result.inventory)} stored secret(s), "
        f"{len(result.findings)} finding(s): {counts}"
    )


def _print_json(result: AuditResult) -> None:
    data = {
        "inventory": [
            {**asdict(s), "updated_at": s.updated_at.isoformat()} for s in result.inventory
        ],
        "findings": [asdict(f) for f in result.findings],
        "notes": [asdict(n) for n in result.notes],
        "counts": _counts(result),
        "incomplete": result.incomplete,
    }
    print(json.dumps(data, indent=2))


def _fail(message: str) -> int:
    print(f"secrets audit: {message}", file=sys.stderr)
    return 2


def _audit_main(args: argparse.Namespace) -> int:
    try:
        manifest = load_manifest(manifest_path(args.manifest))
        repos_root = args.repos_root or manifest.repos_root
        if repos_root is None:
            return _fail("no repos root — pass --repos-root or set repos_root in the manifest")
        if not repos_root.is_dir():
            # A manifest value is not quoted: see the manifest module's error rule.
            where = args.repos_root or "the manifest's repos_root"
            return _fail(f"{where} is not a directory")
        gh = GhCli()
        owner = args.owner or manifest.owner or gh.login()
        checkouts = discover(repos_root, owner)
        if not checkouts:
            whose = args.owner or "the audited owner"
            return _fail(f"no repositories of {whose} are cloned directly under the repos root")
        result = audit(checkouts, manifest, gh, _now())
    except (ManifestError, GhError) as e:
        return _fail(str(e))

    if args.json:
        _print_json(result)
    else:
        _print_text(result, len(checkouts))
    if result.incomplete:
        print("secrets audit: incomplete — see the notes for what was not read", file=sys.stderr)
    return result.exit_code


def main(argv: list[str] | None = None) -> int:
    """Entry point for `jk-standards secrets <action>`."""
    parser = argparse.ArgumentParser(prog="jk-standards secrets")
    actions = parser.add_subparsers(dest="action", required=True)
    p = actions.add_parser(
        "audit",
        help="report stale, missing, unmanaged and orphaned secrets across local clones",
        description="Compare each local clone's secrets: declaration and the operator manifest "
        "with what GitHub holds. Reads names and dates only, never a value.",
    )
    p.add_argument("--manifest", type=Path, help="the operator manifest")
    p.add_argument("--repos-root", type=Path, help="directory whose children are the clones")
    p.add_argument("--owner", help="GitHub owner to audit (default: manifest, then gh's login)")
    p.add_argument("--json", action="store_true", help="print one JSON object")
    return _audit_main(parser.parse_args(argv))
