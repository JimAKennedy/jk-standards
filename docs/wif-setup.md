---
class: gated
---

# Workload Identity Federation setup for GitHub Actions

Status: current (2026-12-15)

This runbook sets up Anthropic Workload Identity Federation (WIF) so a
repository's GitHub Actions jobs call the Anthropic API with their own OIDC
identity instead of a stored `ANTHROPIC_API_KEY`. Nothing long-lived is
stored in GitHub. A job asks GitHub for a short-lived identity token, and
Anthropic exchanges it for an access token only if it matches a federation
rule you wrote.

An organization admin performs these steps once per repository, in the Claude
Console. Facts about Anthropic's Console and API below are from Anthropic's
`wif-providers/github-actions`, `wif-reference` and `wif-admin-api` pages, as
read on 2026-12-07. Where those pages do not document a Console label, this
runbook says so rather than guessing one.

## 1. Observe your claims first

A federation rule matches claims in the identity token, so write it against
claims you have observed, not documentation examples. Anthropic's GitHub
Actions guide shows `sub` values of the form `repo:<owner>/<repo>:…`.
Repositories created after GitHub's 2026-07-15 change carry an immutable
form that embeds numeric IDs instead. A rule copied from the guide never
matches such a repository, and the failure is an opaque
`Authentication failed`.

Run the `oidc-claims.yml` reusable workflow (see the *Adopt in a repo* guide,
Step 5b) with `audience: https://api.anthropic.com` on each event type the rule
must admit: a push to the default branch, a pull request, a scheduled run, a
Dependabot pull request. It prints the decoded claims and never the token.

jk-standards' own observed claims are the worked example below:

| Run | `sub` | `event_name` | `actor_id` |
|---|---|---|---|
| push to `main` (run 47974290058) | `repo:JimAKennedy@3583121/jk-standards@1312343820:ref:refs/heads/main` | `push` | `3583121` |
| same-repo PR #141 (run 47973981509) | `repo:JimAKennedy@3583121/jk-standards@1312343820:pull_request` | `pull_request` | `3583121` |

Both carry `repository_id` `1312343820` and `repository_owner_id` `3583121`,
which unlike names cannot be re-registered by someone else after a rename.

## 2. Prerequisites

- An organization admin on the Claude Console.
- The workspace the jobs should bill to. Bind the rule to exactly one
  workspace, so jobs need no `ANTHROPIC_WORKSPACE_ID`. A rule spanning
  several workspaces makes the exchange fail with `workspace_id_required`
  unless the job names one.
- The organization ID, a UUID, from **Settings → Organization**
  (`platform.claude.com/settings/organization`).

## 3. Create the issuer, service account and rule

Open **Workload identity** (`platform.claude.com/keys/workload-identity`),
choose **Connect workload**, then the **GitHub Actions** tile. The wizard
registers the issuer, creates a service account and creates the rule. The
wizard's per-field labels are not documented, so the values below are given
by their API names.

**Issuer.** Use the issuer URL `https://token.actions.githubusercontent.com`
with discovery-based JWKS. Its ID has the form `fdis_…`. The issuer's maximum
JWT lifetime (`exp` − `iat`) defaults to one hour, which covers GitHub's
roughly five-minute tokens, so leave it. Leave the jti replay check on, as it
is by default: each GitHub token can then be exchanged only once.

**Service account.** The name must match `^[a-z0-9-]+$`, for example
`jk-standards-ci`. Give it the `developer` organization role, never `admin`.
It must be a member of the rule's workspace. The Default Workspace is
implicit, but whether the wizard adds other memberships is not documented,
so check it. The ID has the form `svac_…`.

**Federation rule.** The ID has the form `fdrl_…`. Prefer static matchers,
and use a CEL `condition` only for what they cannot express: Anthropic treats
a condition as a security boundary.

| Field | Value for jk-standards |
|---|---|
| `audience` | `https://api.anthropic.com` |
| `claims` (exact, static) | `repository_id: "1312343820"`, `repository_owner_id: "3583121"` |
| `condition` (CEL over `claims`) | see below |
| target | the service account above |
| workspace | the single evals workspace (`wrkspc_…`), not all workspaces |
| `oauth_scope` | `workspace:developer`. The Console offers only developer and admin, and developer is the narrower one (see §6 for `workspace:inference`) |
| `token_lifetime_seconds` | `3600`, the default; it covers the evals suite, which runs for about 26 minutes |

```cel
claims.sub == "repo:JimAKennedy@3583121/jk-standards@1312343820:ref:refs/heads/main"
  || claims.sub.startsWith("repo:JimAKennedy@3583121/jk-standards@1312343820:ref:refs/tags/v")
  || (claims.event_name == "pull_request" && claims.actor_id == "3583121")
```

The first clause admits every run whose workflow comes from `main`: pushes,
the weekly schedule and manual dispatch. The second admits release-tag
pushes (`v…`), which `release.yml` evaluates before publishing; only someone
with push access can push a tag. The third admits pull requests only when
the maintainer opened them. Dependabot PRs *can* obtain a token. Their
`sub` is the same `…:pull_request` value and their `actor_id` is
`49699333`, so this rule excludes them on purpose: a dependency bump is
third-party code, and it should not hold an Anthropic credential before a
human merges it. Admitting them would take one more clause on that
`actor_id`; make it a deliberate decision. Never widen `sub` with a trailing
wildcard such as `…jk-standards@1312343820:*`: Anthropic warns that this also
matches `pull_request` runs from forks.

The wizard pre-fills values from Anthropic's push-to-`main` example. Check
the static claims list before saving. Every matcher must match, so a
pre-filled `event_name: push` claim silently restricts the rule to push runs,
and every pull request, scheduled run and manual dispatch fails to
authenticate. The rule should carry exactly the two ID claims above.

## 4. Store the IDs as repository variables

The rule, organization and service-account IDs are identifiers, not
credentials. Without a GitHub-issued token that matches the rule they
authenticate nothing. Store them as repository **variables**, which stay
visible in logs and in `gh variable list`, not as secrets:

```sh
gh variable set ANTHROPIC_FEDERATION_RULE_ID --body fdrl_…
gh variable set ANTHROPIC_ORGANIZATION_ID   --body <organization UUID>
gh variable set ANTHROPIC_SERVICE_ACCOUNT_ID --body svac_…
gh variable list
```

The `skill-evals-federated.yml` reusable workflow reads these variables when
its `federation-rule-id`, `organization-id` and `service-account-id` inputs
are empty, so a caller in the same repository can pass nothing. Its caller
must grant `id-token: write`.

## 5. Verify

After the first federated run, open the authentication history tab
(`platform.claude.com/keys/workload-identity?tab=history`). A failed exchange
returns only `Authentication failed` to the job, and the reason shows here,
for example:
- `match_subject_prefix` or another `match_*` reason: the rule does not match
  the token's claims. Compare against the `oidc-claims.yml` output.
- `jti_reused`: a token was exchanged twice. Fetch a fresh one for each
  exchange.
- `workspace_id_required`: the rule spans more than one workspace.

## 6. Managing rules later

The first rule with `org:admin` scope must be created in the Console. Later
issuers and `workspace:inference` rules can be managed through the Admin API.
`workspace:inference` covers only the Messages, Models and OpenAI-compatible
endpoints, and is
not offered in the Console wizard (observed 2026-12-07), so the API is how to narrow a rule below
`workspace:developer`. Its endpoints are
`/v1/organizations/federation_issuers`, `/v1/organizations/federation_rules`
and `/v1/organizations/service_accounts`, called with an OAuth token, so no
Admin API key is needed. Archiving a rule is a soft delete.
