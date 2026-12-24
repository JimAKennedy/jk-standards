---
class: gated
---

# Secrets standard

Status: current (2026-12-24)

This standard says how a repository and its operator handle the credentials
CI needs: which kind of credential to prefer, what every long-lived secret
must have on record, and where that record lives. The toolkit checks the
in-repo half of it with the `secrets-declared` check. The operator-side half
is read with `jk-standards secrets audit`.

The key words **MUST**, **MUST NOT**, **SHOULD**, and **MAY** are used as in
RFC 2119.

## Why

A stored API key is a liability with no expiry date. Each copy has to be
found and replaced when it is rotated: the Actions store and the Dependabot
store of every repository that uses it. A copy that stops working fails
silently until someone notices a red run. This standard came out of exactly
that failure. In jk-standards, both stored copies of an Anthropic key, one in
the Actions store and one in the Dependabot store, stopped working. The
weekly eval run on `main` stayed red for eight weeks, and a Dependabot pull
request was blocked by the same failure. Nothing recorded where the copies
lived, how old they were or how to check them.

## 1. Credential preference order

A workflow that needs a credential **MUST** use the first of these that the
provider supports:

1. **Federation.** The job proves its identity with a GitHub Actions OIDC
   token, and the provider exchanges it for a short-lived credential. Nothing
   is stored. For Anthropic, see the federation runbook
   [`docs/wif-setup.md`](wif-setup.md).
2. **A short-lived token minted per run**, such as a GitHub App installation
   token created inside the job. Only the minting credential is stored, and
   it is narrower than what it mints.
3. **A long-lived secret**, stored in the repository's secret stores. It is
   the last resort, and it **MUST** have the owner record in §2.

## 2. The owner record

Every long-lived secret **MUST** have an owner record with these fields:

| Field | Meaning | Where it lives |
|---|---|---|
| Targets | the repositories and stores (Actions, Dependabot) that hold a copy | the repo's `secrets:` declaration |
| Maximum age | how many days a value may live before it is rotated | the repo's `secrets:` declaration |
| Source of truth | where the current value is kept, off GitHub | the operator's manifest (a keychain reference) |
| Health check | how to confirm a value works without spending real money | the operator's manifest (`check`) |
| Rotation procedure | how a new value is obtained (`manual` when the provider has no creation API) | the operator's manifest (`mint`) |

The record is split on purpose. A repository is often public, so it carries
only what its own workflows need: names, stores and ages. Those are visible
in its workflow files anyway. The cross-repo inventory, which shows where
every value lives across all of an operator's repositories, stays on the
operator's machine.

## 3. Values never on argv, in logs or in output

A secret value **MUST NOT** appear on a command line, in a log or in any
tool's output. A value on an argument list is visible to every process on
the machine (`ps`). Values move only through stdin or a keychain API.
Tooling **MAY** print names, stores and dates freely. It **MUST NOT** print
values, and an error message that would repeat a value **MUST** be
rewritten so it does not.

## 4. Rotation happens from the operator's machine

Secrets **MUST** be rotated from the operator's own machine, using their
own `gh` sign-in and keychain. A CI job **MUST NOT** hold a credential that
can write secrets across repositories. Such a credential would be worth more
to an attacker than everything it rotates, and it would itself need
rotating.

## 5. Both stores are declared explicitly

GitHub keeps Actions secrets and Dependabot secrets in separate stores. A
workflow run triggered by Dependabot sees only the Dependabot store. A secret
that a Dependabot-triggered run needs **MUST** be declared for the
`dependabot` store as well as `actions`, even when the value is the same.
Better still, the workflow **SHOULD** skip the step for Dependabot with a
visible notice, so the secret never needs to be there.

## 6. Federation rules are written from observed claims

GitHub changed the OIDC `sub` claim for repositories created after
2026-07-15. Those repositories carry an immutable form that embeds numeric
owner and repository IDs, and provider documentation still shows the older
`repo:<owner>/<repo>:…` form. A federation rule **MUST** be written against
claims observed from the repository's own runs. The reusable workflow
`.github/workflows/oidc-claims.yml` prints a run's decoded claims, never the
token. [`docs/wif-setup.md`](wif-setup.md) walks through writing an Anthropic
rule from them.

## 7. The repo declaration

A repository declares the secrets its workflows use in the `secrets:`
section of its `jk-standards.yaml`:

```yaml
secrets:
  - name: ANTHROPIC_API_KEY
    stores: [actions, dependabot]
    max_age_days: 90
  - name: AZURE_CLIENT_ID      # an identifier, not a password
    stores: [actions]
    max_age_days: null
```

- `name` is the secret's name. The `GITHUB_` prefix is reserved by GitHub,
  and `GITHUB_TOKEN` is never declared.
- `stores` is a non-empty list drawn from `actions` and `dependabot`.
  Environment and organization secrets are not supported yet.
- `max_age_days` is required. It is a positive integer, or `null` for an
  identifier that is not a password and does not expire.

A repository with no `secrets:` section has not opted in. `secrets: []`
declares that its workflows use no secrets at all. The full field reference
is in [`docs/configuration.md`](configuration.md).

## 8. The operator manifest

The manifest lives at `~/.config/jk-standards/secrets.yaml`. The
`--manifest` flag or the `JK_SECRETS_MANIFEST` environment variable
overrides that path. It **MUST NOT** be committed to any repository, and it
holds names and keychain references, never values. A key named `value`,
`secret`, `password` or `token` is rejected, and so is any unknown key.
Errors name the file and the field, never the offending text, so a value
pasted into the wrong place is not printed.

| Key | Required | Meaning |
|---|---|---|
| `version` | no (1) | schema version; only `1` exists |
| `owner` | no | the GitHub owner whose repositories are audited; defaults to the login `gh` is signed in as |
| `repos_root` | no | the directory whose immediate children are the operator's clones |
| `default_max_age_days` | no (90) | the maximum age for a secret no repository declares |
| `secrets[].id` | yes | a unique handle for the entry |
| `secrets[].name` | no (`id`) | the secret name the entry supplies |
| `secrets[].repos` | no (all) | repositories the entry is scoped to, as `name` or `owner/name` |
| `secrets[].keychain.service`, `.account` | yes | the keychain item that holds the value |
| `secrets[].check` | no | the health-check provider: `anthropic`, `openrouter` or `github-token` |
| `secrets[].mint` | no | the rotation procedure: `manual` |

An entry supplies its `name` to every repository that declares that name, or
only to the repositories under `repos:` when the list is given. When the same
name holds different values in different repositories, each value gets its
own entry, scoped with `repos:`. Two entries that both match one repository
and name are a configuration error. The worked example is
[`templates/secrets-manifest.yaml`](../templates/secrets-manifest.yaml).

## 9. What the toolkit enforces

- **In the repository:** the `secrets-declared` check (secrets-hygiene
  M003/S02) fails on a `secrets.X` that a workflow uses but `secrets:` does
  not declare. It also fails when a secret used on pull requests is not
  declared for the Dependabot store.
- **On the operator's machine:** `jk-standards secrets audit`
  (secrets-hygiene M003/S03) compares every local clone's declarations and
  the manifest against what GitHub actually holds. It reads metadata only,
  through the operator's own `gh` sign-in, and reports:

| Finding | Meaning |
|---|---|
| stale | older than its maximum age: the declared `max_age_days`, or the manifest's `default_max_age_days` when the repository does not declare the name |
| missing | declared for a store that does not hold it |
| unmanaged | stored but not declared for that store, or declared with no manifest entry that supplies it |
| orphaned | a manifest entry that no audited repository holds or declares |

`audit` covers the repositories of one owner that are cloned directly under
the repos root. It reads each declaration from the clone's working tree, so
a clone that is behind its remote is judged by what it has checked out.
Archived repositories are skipped with a note. The exit code is 0 when
clean and 1 when there are findings. It is 2 when the audit could not run,
or when a repository or its configuration could not be read, even if other
repositories have findings.
