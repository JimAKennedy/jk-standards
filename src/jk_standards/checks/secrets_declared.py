"""secrets-declared: every secret a workflow uses is declared in jk-standards.yaml.

The secrets standard (docs/secrets-standard.md) asks each repository to declare
the secrets its workflows use, with the stores that must hold them and how old
they may get. This check is the in-repo half of that record: it fails when a
workflow reads ``secrets.X`` and the repo's ``secrets:`` section does not
declare X. A repo with no ``secrets:`` section has not opted in, and the check
skips; ``secrets: []`` declares that no secrets are used at all.

Rule and mechanism:

  - **References.** Every line of every workflow is scanned for
    ``secrets.NAME``, ``secrets['NAME']`` and ``secrets["NAME"]``. Full-line
    YAML comments are skipped; an inline ``#`` is not, because inside a
    ``run:`` script it is a shell comment and the expression still expands.
    ``GITHUB_TOKEN`` is always exempt.
  - **Repo-secret context.** A reference reads a *repository* secret only when
    its workflow runs on a trigger of its own (anything but ``workflow_call``),
    or when a local caller (``uses: ./…``) invokes it with ``secrets: inherit``.
    A workflow reachable only through ``workflow_call`` reads what its caller
    passes, so its references are inputs, not repo secrets — unless a local
    caller inherits, which hands it the repository's secrets again; such a
    finding names the caller. With an explicit ``secrets: {X: ${{ secrets.Y }}}``
    mapping, Y is a reference in the caller's own file and is checked there.
  - **The Dependabot store.** In a repo with ``.github/dependabot.yml``, a
    secret read on ``pull_request``, ``pull_request_review`` or
    ``pull_request_review_comment`` — directly, or through an inheriting
    local caller on one of those — must also be declared for the
    ``dependabot`` store, because a Dependabot-triggered run sees only that
    store.

Limits, stated rather than guessed at: a reusable workflow in another
repository (``owner/repo/…@ref``) is not read, and Dependabot-triggered
``push`` runs (an unfiltered ``on: push`` on a Dependabot branch) are not
covered.

Escape hatch: ``# secrets-declared-ok: <reason>`` on the flagged line itself
suppresses that line's findings. The reason is required; a bare marker does
not suppress.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from jk_standards import output, workflows
from jk_standards.config import Config

_REF_RE = re.compile(
    r"(?<![\w.])secrets\s*(?:\.\s*([A-Za-z_][A-Za-z0-9_]*)"
    r"|\[\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]\s*\])"
)
_MARKER_RE = re.compile(r"#\s*secrets-declared-ok\s*:\s*\S")
_EXEMPT = {"GITHUB_TOKEN"}
_PR_EVENTS = {"pull_request", "pull_request_review", "pull_request_review_comment"}


@dataclass
class _Workflow:
    rel: str
    own_events: set[str]
    refs: list[tuple[int, str, str]]  # (line, name, line text)
    # (callee rel path, inherits, line of the `uses:` key)
    calls: list[tuple[str, bool, int]] = field(default_factory=list)


def _events(on: object) -> set[str]:
    """The trigger names of an ``on:`` value, in any of its three shapes."""
    if isinstance(on, str):
        return {on}
    if isinstance(on, list):
        return {str(e) for e in on}
    if isinstance(on, dict):
        return {str(k) for k in on}
    return set()


def _references(text: list[str]) -> list[tuple[int, str, str]]:
    refs: list[tuple[int, str, str]] = []
    for i, line in enumerate(text, start=1):
        if line.lstrip().startswith("#"):
            continue
        seen: set[str] = set()
        for m in _REF_RE.finditer(line):
            name = m.group(1) or m.group(2)
            if name in _EXEMPT or name in seen:
                continue
            seen.add(name)
            refs.append((i, name, line))
    return refs


def _load(root: Path, path: Path) -> _Workflow | None:
    data, lines = workflows.load_workflow(path)
    if not isinstance(data, dict):
        return None
    rel = path.relative_to(root).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    wf = _Workflow(
        rel=rel,
        own_events=_events(data.get("on")) - {"workflow_call"},
        refs=_references(text),
    )
    jobs = data.get("jobs")
    if isinstance(jobs, dict):
        for job_name, job in jobs.items():
            if not isinstance(job, dict):
                continue
            uses = job.get("uses")
            if not isinstance(uses, str) or not uses.strip().startswith("./"):
                continue
            callee = uses.strip().removeprefix("./")
            inherits = job.get("secrets") == "inherit"
            wf.calls.append((callee, inherits, lines.get(("jobs", job_name, "uses"), 1)))
    return wf


def _secret_events(wfs: dict[str, _Workflow]) -> dict[str, set[str]]:
    """Events under which each workflow reads repository secrets.

    A workflow's own triggers, plus — through ``secrets: inherit`` only — the
    events of every local caller that is itself reading repository secrets.
    Iterated to a fixed point, so inherit chains and cycles both resolve.
    """
    events = {rel: set(wf.own_events) for rel, wf in wfs.items()}
    changed = True
    while changed:
        changed = False
        for rel, wf in wfs.items():
            for callee, inherits, _ in wf.calls:
                if not inherits or callee not in events:
                    continue
                before = len(events[callee])
                events[callee] |= events[rel]
                if len(events[callee]) != before:
                    changed = True
    return events


def run(root: Path, cfg: Config) -> int:
    if cfg.secrets is None:
        output.summary("secrets-declared: no secrets: section in the config — skipped")
        return 0

    paths = workflows.iter_workflow_files(root, cfg.workflow_perm_dir, cfg.workflow_perm_extensions)
    wfs: dict[str, _Workflow] = {}
    for path in paths:
        wf = _load(root, path)
        if wf is not None:
            wfs[wf.rel] = wf

    declared = {s.name: s for s in cfg.secrets}
    has_dependabot = any(
        (root / ".github" / name).is_file() for name in ("dependabot.yml", "dependabot.yaml")
    )
    secret_events = _secret_events(wfs)
    inheritors: dict[str, tuple[str, int]] = {}
    for rel, wf in wfs.items():
        for callee, inherits, line in wf.calls:
            if inherits and secret_events.get(rel) and callee not in inheritors:
                inheritors[callee] = (rel, line)

    errors = 0
    checked = 0
    for rel, wf in wfs.items():
        events = secret_events[rel]
        if not events:
            continue  # reachable only as a callee that receives explicit inputs
        via = ""
        if not wf.own_events and rel in inheritors:
            caller, line = inheritors[rel]
            via = f" (via inherit from {caller}:{line})"
        for lineno, name, text in wf.refs:
            checked += 1
            if _MARKER_RE.search(text):
                continue
            decl = declared.get(name)
            if decl is None:
                output.error(
                    rel,
                    lineno,
                    f"secrets.{name} is not declared in jk-standards.yaml{via} — add it "
                    f"under secrets: with its stores and max_age_days "
                    f"(or add # secrets-declared-ok: <reason>)",
                )
                errors += 1
                continue
            pr_events = sorted(events & _PR_EVENTS)
            if has_dependabot and pr_events and "dependabot" not in decl.stores:
                output.error(
                    rel,
                    lineno,
                    f"secrets.{name} is used on {pr_events[0]}{via} but not declared for "
                    f"the dependabot store — a Dependabot-triggered run sees only that "
                    f"store (declare it, or skip the step for Dependabot and add "
                    f"# secrets-declared-ok: <reason>)",
                )
                errors += 1

    if errors == 0:
        output.summary(
            f"secrets-declared: {checked} repo-secret reference(s) across {len(wfs)} "
            f"workflow(s), all declared"
        )
    return errors
