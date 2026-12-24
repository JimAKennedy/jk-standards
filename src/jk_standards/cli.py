"""jk-standards CLI.

  jk-standards <check-name> [--root DIR] [--config FILE] [--base REF]
  jk-standards all           run every configured static check; doc-drift
                             too when a git base ref is available
  jk-standards list          list available checks
  jk-standards install-skills    vendor skills from skills-lock.json
  jk-standards install-commands  vendor workflow commands from skills-lock.json
  jk-standards oidc-claims       decode an OIDC token from stdin; print claims only
  jk-standards secrets audit     report stale, missing, unmanaged and orphaned
                                 secrets across the operator's local clones

Exit codes: 0 clean, 1 violations found, 2 usage/config error.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from jk_standards import __version__, emit, oidc_claims, skills_install
from jk_standards.checks import CHECKS, STATIC_CHECKS, doc_coverage
from jk_standards.config import ConfigError, load_config
from jk_standards.gitutil import GitError
from jk_standards.secrets_hygiene import cli as secrets_cli


def _emit_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="jk-standards emit")
    parser.add_argument("name", choices=[*emit.EMITTERS, "all"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--check", action="store_true", help="fail on drift instead of writing")
    args = parser.parse_args(argv)
    return emit.run(args.root.resolve(), args.name, args.check)


# argparse can't express `emit`/`install-skills` as either a top-level verb OR
# a check name without subparsers (a bigger refactor). Split argv before
# argparse sees it: skip past `--flag value` pairs to locate the verb, then hand
# the remainder to that verb's subparser.
_PRE_EMIT_FLAGS_WITH_VALUE = {"--root", "--config", "--base"}


def _extract_verb_argv(raw: list[str], verb: str) -> list[str] | None:
    """Return the argv following `verb` if it appears as the verb token, else None."""
    i = 0
    pre: list[str] = []
    while i < len(raw):
        tok = raw[i]
        if tok == verb:
            return pre + raw[i + 1 :]
        if tok in _PRE_EMIT_FLAGS_WITH_VALUE and i + 1 < len(raw):
            pre.extend(raw[i : i + 2])
            i += 2
            continue
        if tok.startswith("--") and "=" in tok:
            pre.append(tok)
            i += 1
            continue
        return None
    return None


def main(argv: list[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv

    emit_argv = _extract_verb_argv(raw, "emit")
    if emit_argv is not None:
        return _emit_main(emit_argv)

    install_argv = _extract_verb_argv(raw, "install-skills")
    if install_argv is not None:
        return skills_install.main(install_argv)

    commands_argv = _extract_verb_argv(raw, "install-commands")
    if commands_argv is not None:
        return skills_install.commands_main(commands_argv)

    claims_argv = _extract_verb_argv(raw, "oidc-claims")
    if claims_argv is not None:
        return oidc_claims.main(claims_argv)

    secrets_argv = _extract_verb_argv(raw, "secrets")
    if secrets_argv is not None:
        return secrets_cli.main(secrets_argv)

    parser = argparse.ArgumentParser(prog="jk-standards", description=__doc__)
    parser.add_argument("check", choices=[*CHECKS, "all", "list"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--base", default=None, help="git base ref for doc-drift")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="doc-coverage only: record/ratchet the per-module floor map at "
        "baselines/doc-coverage.json instead of checking against it",
    )
    parser.add_argument(
        "--allow-regression",
        action="store_true",
        help="with --update-baseline: permit lowering a recorded floor (D015)",
    )
    parser.add_argument("--version", action="version", version=__version__)
    # pre-commit passes matched filenames; the checks scan configured roots
    # themselves, so filenames are accepted and ignored.
    parser.add_argument("files", nargs="*", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.check == "list":
        for name in CHECKS:
            print(name)
        return 0

    root = args.root.resolve()
    try:
        cfg = load_config(root, args.config)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2

    # --allow-regression is meaningful only alongside the record/ratchet writer.
    if args.allow_regression and not args.update_baseline:
        print("--allow-regression requires --update-baseline", file=sys.stderr)
        return 2

    try:
        if args.update_baseline:
            # The baseline writer is a dedicated action, not a check — it must
            # never be reached through the generic CHECKS[...] run path, and a
            # plain doc-coverage run must never write the floor map.
            if args.check != "doc-coverage":
                print("--update-baseline is only valid for doc-coverage", file=sys.stderr)
                return 2
            errors = doc_coverage.update_baseline(root, cfg, allow_regression=args.allow_regression)
        elif args.check == "all":
            # status-prose always runs (presence arm); its accuracy arm is
            # diff-scoped and self-skips when no base ref is available, so base
            # is threaded through unconditionally and the check decides.
            errors = sum(
                CHECKS[name](root, cfg, base=args.base)
                if name == "status-prose"
                else CHECKS[name](root, cfg)
                for name in STATIC_CHECKS
            )
            if args.base or os.environ.get("GITHUB_BASE_REF"):
                errors += CHECKS["doc-drift"](root, cfg, base=args.base)
            else:
                print("doc-drift: no --base or GITHUB_BASE_REF — skipped")
        elif args.check == "doc-drift":
            errors = CHECKS["doc-drift"](root, cfg, base=args.base)
        elif args.check == "status-prose":
            errors = CHECKS["status-prose"](root, cfg, base=args.base)
        else:
            errors = CHECKS[args.check](root, cfg)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    except GitError as e:
        print(f"git error: {e}", file=sys.stderr)
        return 2

    if errors:
        print(f"\n{errors} violation(s) found.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
