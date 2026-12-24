"""Find the operator's local clones: the repos `secrets audit` covers.

Only the immediate children of the repos root are considered. A child counts
when it is a git checkout whose ``origin`` is on github.com and belongs to the
audited owner. Several checkouts of one repository (worktrees, second clones)
collapse to one entry, preferring a full clone over a worktree.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from jk_standards.gitutil import GitError, _git

_GITHUB_URL_RE = re.compile(
    r"^(?:https://(?:[^/@]+@)?github\.com/|(?:ssh://)?git@github\.com[:/])"
    r"(?P<owner>[^/\s]+)/(?P<name>[^/\s]+?)(?:\.git)?/?$"
)


@dataclass(frozen=True)
class Checkout:
    """One GitHub repository (``owner/name``) and the local path that represents it."""

    slug: str
    path: Path


def github_slug(url: str) -> str | None:
    """The ``owner/name`` a github.com remote URL points at, or ``None`` for any other URL."""
    match = _GITHUB_URL_RE.match(url.strip())
    return f"{match['owner']}/{match['name']}" if match else None


def discover(repos_root: Path, owner: str) -> list[Checkout]:
    """Every distinct repo of ``owner`` cloned directly under ``repos_root``, sorted by slug."""
    # GitHub slugs are case-insensitive, so both the owner filter and the
    # dedupe compare lowercased; the reported slug keeps the remote's spelling.
    found: dict[str, tuple[bool, Checkout]] = {}
    for child in sorted(repos_root.iterdir()):
        dot_git = child / ".git"
        # Requiring the child's own `.git` keeps a plain subdirectory from
        # reporting the origin of a repository that encloses the root.
        if not dot_git.exists():
            continue
        try:
            slug = github_slug(_git(child, "remote", "get-url", "origin"))
        except (GitError, OSError):
            continue
        if slug is None or slug.split("/")[0].lower() != owner.lower():
            continue
        is_clone = dot_git.is_dir()  # a worktree's `.git` is a file
        known = found.get(slug.lower())
        if known is None or (is_clone and not known[0]):
            found[slug.lower()] = (is_clone, Checkout(slug=slug, path=child))
    return [checkout for _, (_, checkout) in sorted(found.items())]
