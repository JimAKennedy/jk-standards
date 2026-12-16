---
class: plan
---

# M003/S01 plan — The standard and the declaration format

Status: current (2026-12-16)

**Slice:** M003/S01, in `docs/plans/secrets-hygiene/ledger.md`
**Rows:** R9, R10
**Classification:** architectural; design in this plan and `M003-decisions.md` (2026-12-16)

## Task status

- [ ] Task 1 — the `secrets:` declaration in `config.py` (R10)
- [ ] Task 2 — the operator manifest loader and its template (R10)
- [ ] Task 3 — `docs/secrets-standard.md`, the configuration docs, and the repo's own empty declaration (R9, R10)

## Definition of Done

Copied from the ledger:

- [ ] `docs/secrets-standard.md` (`class: gated`) states the credential
      preference order, the owner-record fields, the
      never-on-argv/logs/output rule, rotation from the operator's machine,
      explicit declaration of both stores, and writing federation rules from
      observed claims. It cites the M001 diagnostic and the M002 runbook.
- [ ] `jk-standards.yaml` accepts a `secrets:` section (name, stores,
      maximum age), validated in `config.py` and present in the emitted
      config schema
- [ ] The operator manifest schema (keychain reference, check provider,
      mint provider, repos root) is documented, with
      `templates/secrets-manifest.yaml` as the worked example
- [ ] jk-standards declares its own secrets, an empty set after M002

## Validation

| Token | Command (from `.jk/validations.yml`) |
|---|---|
| `format` | `pre-commit run --all-files` |
| `unit` | `pytest -q` |
| `emit-fresh` | `jk-standards emit all --check` |
| `discipline` | `jk-standards all` (plus `--base main` for the drift and status arms) |
| `gate` | `scripts/verify.sh` |

## Task 1 — the `secrets:` declaration in `config.py` (R10)

**Files:** modify `src/jk_standards/config.py` and `tests/test_config.py`.
Re-emit `config-schema.json` and `doc-coverage.json`, which a `src/`
line-shift stales. The `configuration.md` and `configuration.mdx` drift
pair lands in Task 3, so this commit carries `Docs-Not-Affected:` naming
Task 3.

The format:

```yaml
secrets:
  - name: ANTHROPIC_API_KEY
    stores: [actions, dependabot]
    max_age_days: 90
  - name: AZURE_CLIENT_ID      # an identifier, not a password
    stores: [actions]
    max_age_days: null
```

Steps:

1. Write the failing tests first in `tests/test_config.py`:
   - an absent section gives `cfg.secrets is None`, and `secrets: []` gives
     `[]`;
   - a valid entry parses to `DeclaredSecret(name, stores, max_age_days)`,
     with `stores` order-preserved;
   - each of these raises `ConfigError`:
     - a non-list section;
     - a non-mapping entry;
     - a missing `name`, `stores` or `max_age_days`;
     - a name that fails `^[A-Za-z_][A-Za-z0-9_]*$` or starts `GITHUB_`
       (GitHub reserves the prefix);
     - an empty `stores`, an unknown store, or a duplicated store;
     - `environment` as a store, with a "not yet supported" message;
     - `max_age_days` that is a bool, a float, a string, 0 or negative;
     - the same name declared twice;
   - `max_age_days: null` is accepted as `None`.
2. Run the tests and see them fail for the missing field.
3. Implement `DeclaredSecret` (dataclass) and a `secrets: list[DeclaredSecret] | None = None`
   field on `Config`, with a commented rationale like its neighbours.
   Add `_declared_secrets(value)` beside the other `_validate` helpers, in
   the same "reject, never coerce" style, and call it from `load_config`.
   Export `SECRET_STORES = ("actions", "dependabot")` for S02 and S03 to
   reuse.
4. Run the tests to green, then `jk-standards emit all`, then the
   validation set.

## Task 2 — the operator manifest loader and its template (R10)

**Files:**
- create `src/jk_standards/secrets_hygiene/__init__.py` and
  `src/jk_standards/secrets_hygiene/manifest.py`
- create `templates/secrets-manifest.yaml`
- create `tests/test_secrets_manifest.py`
- re-emit `doc-coverage.json`

The schema, as decided:

```yaml
version: 1
owner: JimAKennedy            # optional; defaults to gh's signed-in login
repos_root: ~/dev             # optional; --repos-root overrides
default_max_age_days: 90      # optional; for secrets no repo declares
secrets:
  - id: anthropic-drumgenerator
    name: ANTHROPIC_API_KEY   # optional; defaults to id
    repos: [DrumGenerator]    # optional; omitted = every repo declaring the name
    keychain: {service: jk-standards, account: anthropic-drumgenerator}
    check: anthropic          # optional: anthropic | openrouter | github-token
    mint: manual              # optional: manual
```

Steps:

1. Write the failing tests first in `tests/test_secrets_manifest.py`:
   - `manifest_path(flag, environ)` resolves the flag, then
     `JK_SECRETS_MANIFEST`, then `~/.config/jk-standards/secrets.yaml`;
   - a missing file loads as an empty `Manifest` (with `version` 1 and the
     default 90), and a malformed file raises `ManifestError`;
   - the following raise `ManifestError`:
     - an unknown version;
     - a duplicate `id`;
     - a missing `keychain.service` or `keychain.account`;
     - an unknown `check` or `mint`;
     - a non-list `repos`;
     - a bad `default_max_age_days`;
     - any key named `value`, `secret` or `password`, anywhere (names, never
       values);
   - `repos` entries accept `name` or `owner/name` and normalise to
     `owner/name` against `owner` when one is set;
   - `entries_for(repo, name)` returns the matching entries, and two
     matches are reported by `Manifest.ambiguities()`;
   - `templates/secrets-manifest.yaml` loads cleanly, which keeps the
     worked example honest.
2. Run the tests and see them fail.
3. Implement `manifest.py` with dataclasses `KeychainRef`, `ManifestEntry`
   and `Manifest`, plus `load_manifest(path)` and `manifest_path(...)`. It
   uses `yaml.safe_load` only. Write the template with comments explaining
   each field.
4. Run the tests to green, then `emit all`, then the validation set.

## Task 3 — the standard, the configuration docs, and the empty declaration (R9, R10)

**Files:**
- create `docs/secrets-standard.md` (`class: gated`, with a `Status:`
  anchor)
- modify `docs/configuration.md` and
  `site/src/content/docs/reference/configuration.mdx` (the `secrets:`
  section)
- modify `jk-standards.yaml` (`secrets: []`, with a comment naming M002)
- modify `.github/docs-drift-map.yml`, mapping
  `src/jk_standards/secrets_hygiene/**` and
  `templates/secrets-manifest.yaml` to `docs/secrets-standard.md`
- modify `CHANGELOG.md` `[Unreleased]`

Steps:

1. Write the standard. It has these sections:
   - **Credential preference order:** federation, then a per-run minted
     token, then a long-lived secret.
   - **The owner record:** source of truth (the manifest's keychain
     reference), targets (the repo declaration's stores), maximum age,
     rotation procedure (`mint`, M004) and health check (`check`, M004).
     It says which half lives in the public repo declaration and which in
     the private manifest, and why (D2).
   - **Values never on argv, in logs or in output:** stdin and the keychain
     API only.
   - **Rotation from the operator's machine:** no CI job holds rotation
     credentials.
   - **Both stores declared explicitly:** the Dependabot gap that triggered
     this programme.
   - **Federation rules from observed claims:** the post-2026-07-15 `sub`
     format. It cites `oidc-claims.yml` (M001) and `docs/wif-setup.md`
     (M002).
   - **The declaration format** (cross-linked to `configuration.md`) and
     **the manifest schema** (with `templates/secrets-manifest.yaml`).
   - **What the toolkit enforces:** `secrets-declared` (S02) and
     `secrets audit` (S03), named as landing in this milestone. Their
     sections are filled in by S02 and S03.
2. Add `secrets: []` to `jk-standards.yaml`. `jk-standards all` must stay
   green.
3. Document the section in both configuration docs.
4. Run the full validation set, including `jk-standards all --base main`
   for the drift and completeness arms. `doc-completeness` needs the new
   doc to be mapped, which the drift-map entry provides.
5. Tick the DoD boxes, set the slice to `done` in the ledger, and append
   the evidence.
