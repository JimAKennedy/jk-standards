"""Operator-side secrets hygiene: the private manifest and the `secrets` CLI verb.

The per-repo half of the owner record (which secrets a repo's workflows use,
in which stores, and how old they may get) is the `secrets:` declaration in
each repo's `jk-standards.yaml`, parsed by `jk_standards.config`. This package
holds the operator's half, which never lives in a repo: where each value is
kept (a keychain reference) and how it is checked and minted. See
docs/secrets-standard.md.
"""
