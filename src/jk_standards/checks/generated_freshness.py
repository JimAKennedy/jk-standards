"""generated-freshness: generated docs must diff clean against their generator.

Every configured doc is snapshotted before any generator runs. Each distinct
command then runs once, the docs that name it are compared with their
snapshots, and every configured doc is restored — after a pass, a drift, a
failing generator or an interrupt — so the check is idempotent and leaves the
configured docs as it found them. Other files a generator writes are outside
the check's knowledge and are not restored.

A drifted doc means someone edited the source of truth without committing the
regenerated output — the fix is to run the command and commit.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from jk_standards import output
from jk_standards.config import Config


def _read(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def _restore(root: Path, snapshots: dict[str, bytes | None]) -> None:
    """Put every configured doc back, removing one that was not there before."""
    for doc, content in snapshots.items():
        path = root / doc
        if _read(path) == content:
            continue
        if content is None:
            path.unlink()
        else:
            path.write_bytes(content)


def run(root: Path, cfg: Config) -> int:
    if not cfg.generated:
        output.summary("generated-freshness: no generated docs configured — skipped")
        return 0

    # Snapshot everything first: a generator may write a doc that belongs to a
    # later entry, which would otherwise be compared with its own new text.
    snapshots = {entry.doc: _read(root / entry.doc) for entry in cfg.generated}
    docs_by_command: dict[str, list[str]] = {}
    for entry in cfg.generated:
        docs_by_command.setdefault(entry.command, []).append(entry.doc)

    errors = 0
    for command, docs in docs_by_command.items():
        present = [doc for doc in docs if snapshots[doc] is not None]
        for doc in docs:
            if snapshots[doc] is None:
                output.error(doc, 1, f"generated doc missing — run: {command}")
                errors += 1
        if not present:
            continue

        try:
            result = subprocess.run(
                command, shell=True, cwd=root, capture_output=True, text=True, check=False
            )
            regenerated = {doc: _read(root / doc) for doc in present}
        finally:
            _restore(root, snapshots)

        for doc in present:
            if result.returncode != 0:
                message = f"generator failed ({command}): {result.stderr.strip()[:200]}"
            elif regenerated[doc] != snapshots[doc]:
                message = f"generated content drifted — run '{command}' and commit the result"
            else:
                continue
            output.error(doc, 1, message)
            errors += 1

    if errors == 0:
        output.summary(f"generated-freshness: {len(cfg.generated)} generated doc(s) fresh")
    return errors
