"""Operator manifest tests (secrets-hygiene M003/S01, R10).

The manifest holds names and keychain references, never values; these tests
pin its location resolution, schema validation, and repo-scoped matching.
"""

from pathlib import Path

import pytest

from jk_standards.secrets_hygiene.manifest import (
    DEFAULT_MANIFEST,
    KeychainRef,
    ManifestError,
    load_manifest,
    manifest_path,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "secrets.yaml"
    path.write_text(text, encoding="utf-8")
    return path


ENTRY = "  - id: anthropic\n    keychain: {service: jk-standards, account: anthropic}\n"


# --- location ------------------------------------------------------------------


def test_manifest_path_prefers_flag_then_env_then_default(tmp_path):
    flag = tmp_path / "flag.yaml"
    env = {"JK_SECRETS_MANIFEST": str(tmp_path / "env.yaml")}
    assert manifest_path(flag, env) == flag
    assert manifest_path(None, env) == tmp_path / "env.yaml"
    assert manifest_path(None, {}) == DEFAULT_MANIFEST
    assert Path.home() / ".config" / "jk-standards" / "secrets.yaml" == DEFAULT_MANIFEST


def test_missing_manifest_loads_empty(tmp_path):
    m = load_manifest(tmp_path / "absent.yaml")
    assert m.entries == []
    assert m.version == 1
    assert m.default_max_age_days == 90
    assert m.owner is None
    assert m.repos_root is None
    assert m.exists is False


# --- schema ----------------------------------------------------------------------


def test_full_entry_parses(tmp_path):
    m = load_manifest(
        write(
            tmp_path,
            "version: 1\n"
            "owner: octo\n"
            "repos_root: ~/dev\n"
            "default_max_age_days: 30\n"
            "secrets:\n"
            "  - id: anthropic-drum\n"
            "    name: ANTHROPIC_API_KEY\n"
            "    repos: [DrumGenerator, other/Thing]\n"
            "    keychain: {service: jk-standards, account: anthropic-drum}\n"
            "    check: anthropic\n"
            "    mint: manual\n",
        )
    )
    assert m.exists is True
    assert m.owner == "octo"
    assert m.repos_root == Path.home() / "dev"
    assert m.default_max_age_days == 30
    (e,) = m.entries
    assert e.id == "anthropic-drum"
    assert e.name == "ANTHROPIC_API_KEY"
    assert e.repos == ["octo/DrumGenerator", "other/Thing"]
    assert e.keychain == KeychainRef(service="jk-standards", account="anthropic-drum")
    assert e.check == "anthropic"
    assert e.mint == "manual"


def test_name_defaults_to_id_and_repos_to_unscoped(tmp_path):
    (e,) = load_manifest(write(tmp_path, "secrets:\n" + ENTRY)).entries
    assert e.name == "anthropic"
    assert e.repos is None
    assert e.check is None
    assert e.mint is None


@pytest.mark.parametrize(
    ("body", "fragment"),
    [
        ("- a\n", "mapping"),
        ("version: 2\n", "version"),
        ("default_max_age_days: 0\n", "default_max_age_days"),
        ("default_max_age_days: true\n", "default_max_age_days"),
        ("secrets: {}\n", "must be a list"),
        ("secrets:\n" + ENTRY + ENTRY, "duplicate id"),
        ("secrets:\n  - id: x\n", "keychain"),
        ("secrets:\n  - id: x\n    keychain: {service: s}\n", "account"),
        ("secrets:\n  - id: x\n    keychain: {account: a}\n", "service"),
        ("secrets:\n  - keychain: {service: s, account: a}\n", "'id'"),
        ("secrets:\n" + ENTRY + "    check: vault\n", "check"),
        ("secrets:\n" + ENTRY + "    mint: auto\n", "mint"),
        ("secrets:\n" + ENTRY + "    repos: DrumGenerator\n", "repos"),
        ("secrets:\n" + ENTRY + "    name: 9BAD\n", "name"),
        ("secrets:\n" + ENTRY + "    value: sk-live\n", "value"),
        ("secrets:\n" + ENTRY + "    password: hunter2\n", "password"),
        ("secrets:\n  - id: x\n    keychain: {service: s, account: a, secret: z}\n", "secret"),
        ("token: abc\nsecrets: []\n", "token"),
        ("secrets:\n  - id: x\n    repos: [a]\n    keychain: {service: s, account: a}\n", "owner"),
    ],
)
def test_rejects_out_of_shape(tmp_path, body, fragment):
    with pytest.raises(ManifestError) as exc:
        load_manifest(write(tmp_path, body))
    assert fragment in str(exc.value)


def test_value_rejection_never_echoes_the_value(tmp_path):
    with pytest.raises(ManifestError) as exc:
        load_manifest(write(tmp_path, "secrets:\n" + ENTRY + "    value: sk-SENTINEL\n"))
    assert "sk-SENTINEL" not in str(exc.value)


def test_malformed_yaml_is_a_manifest_error(tmp_path):
    with pytest.raises(ManifestError):
        load_manifest(write(tmp_path, "secrets: [\n"))


# --- matching --------------------------------------------------------------------


def test_entries_for_scopes_by_repo(tmp_path):
    m = load_manifest(
        write(
            tmp_path,
            "owner: octo\nsecrets:\n"
            "  - id: shared\n    name: KEY\n    keychain: {service: s, account: shared}\n"
            "  - id: drum\n    name: KEY\n    repos: [Drum]\n"
            "    keychain: {service: s, account: drum}\n",
        )
    )
    assert [e.id for e in m.entries_for("octo/Other", "KEY")] == ["shared"]
    assert [e.id for e in m.entries_for("octo/Drum", "KEY")] == ["shared", "drum"]
    assert m.entries_for("octo/Drum", "NOPE") == []


def test_template_loads_cleanly():
    m = load_manifest(REPO_ROOT / "templates" / "secrets-manifest.yaml")
    assert m.exists
    assert m.entries
