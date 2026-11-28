from pathlib import Path

import pytest

from budget.config import Config, ConfigError, load_config


def _write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "budget.toml"
    p.write_text(body, encoding="utf-8")
    return p


def _raises(path: Path) -> ConfigError:
    with pytest.raises(ConfigError) as ei:
        load_config(path)
    assert "QZXCANARY" not in str(ei.value)
    assert ei.value.__context__ is None
    assert ei.value.__cause__ is None
    return ei.value


def test_load_config_ok(tmp_path: Path) -> None:
    p = _write(
        tmp_path,
        'owner_names = [" Jane Doe "]\ndeny_terms = ["ACME"]\n'
        'db_path = "/abs/x.db"\nrules_path = "/abs/r.json"\n',
    )
    assert load_config(p) == Config(
        ("Jane Doe",), ("ACME",), Path("/abs/x.db"), Path("/abs/r.json")
    )


def test_defaults(tmp_path: Path) -> None:
    cfg = load_config(_write(tmp_path, 'owner_names = ["Jane Doe"]\n'))
    assert cfg.deny_terms == ()
    assert cfg.db_path == tmp_path / "data" / "budget.db"
    assert cfg.rules_path == tmp_path / "data" / "rules.json"


def test_missing_config_raises(tmp_path: Path) -> None:
    missing = tmp_path / "nope.toml"
    msg = str(_raises(missing))
    assert msg == f"config file not found: {missing} (set it with --config PATH)"


def test_invalid_toml_raises(tmp_path: Path) -> None:
    _raises(_write(tmp_path, 'owner_names = ["QZXCANARY"\n'))


def test_empty_owner_names_raises(tmp_path: Path) -> None:
    _raises(_write(tmp_path, "owner_names = []\n"))


def test_missing_owner_names_raises(tmp_path: Path) -> None:
    _raises(_write(tmp_path, 'deny_terms = ["ACME"]\n'))


@pytest.mark.parametrize(
    "body",
    [
        'owner_names = "QZXCANARY"\n',
        "owner_names = [1]\n",
        'owner_names = ["QZXCANARY"]\ndeny_terms = "QZXCANARY"\n',
        'owner_names = ["QZXCANARY"]\ndeny_terms = [2]\n',
        'owner_names = ["QZXCANARY"]\ndb_path = 3\n',
        'owner_names = ["QZXCANARY"]\nrules_path = []\n',
    ],
)
def test_wrong_types_raise(tmp_path: Path, body: str) -> None:
    _raises(_write(tmp_path, body))


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "   ",
        "Q",
        " q ",
        "card",
        "Email",
        "PHONE",
        "postal",
        "num",
        "person",
        "e-transfer",
        "Transfer",
    ],
)
@pytest.mark.parametrize("key", ["owner_names", "deny_terms"])
def test_bad_entries_raise(tmp_path: Path, key: str, bad: str) -> None:
    other = "deny_terms" if key == "owner_names" else "owner_names"
    body = f'{key} = ["QZXCANARY", "{bad}"]\n{other} = ["VLMTEST"]\n'
    _raises(_write(tmp_path, body))


def test_unknown_key_raises(tmp_path: Path) -> None:
    err = _raises(
        _write(tmp_path, 'owner_names = ["Jane Doe"]\nQZXCANARY = "QZXCANARY"\n')
    )
    assert "unknown" in str(err)


def test_relative_paths_resolved(tmp_path: Path) -> None:
    p = _write(
        tmp_path,
        'owner_names = ["Jane Doe"]\ndb_path = "x/y.db"\nrules_path = "r.json"\n',
    )
    cfg = load_config(p)
    assert cfg.db_path == tmp_path / "x" / "y.db"
    assert cfg.rules_path == tmp_path / "r.json"


def test_pii_terms_adds_name_tokens_dedup() -> None:
    cfg = Config(
        ("Shivam Kaushik", "shivam", "A B"),
        ("kaushik", "ACME"),
        Path("d"),
        Path("r"),
    )
    assert cfg.pii_terms() == ("Shivam Kaushik", "shivam", "A B", "Kaushik", "ACME")


def test_pii_terms_drops_tokens_equal_to_scrub_tokens() -> None:
    cfg = Config(
        ("Card Num Transfer Doe", "e-transfer Person"), (), Path("d"), Path("r")
    )
    assert cfg.pii_terms() == ("Card Num Transfer Doe", "e-transfer Person", "Doe")


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ('owner_names = ["x"\n', "config file is not valid TOML"),
        ('owner_names = ["Jane"]\nzz = 1\n', "unknown config key"),
        ("owner_names = []\n", "owner_names must be a non-empty list of names"),
        ('owner_names = ["Jane"]\ndeny_terms = [1]\n', "invalid deny_terms"),
        (
            'owner_names = ["Jane"]\ndb_path = 3\n',
            "db_path and rules_path must be strings",
        ),
    ],
)
def test_error_messages_exact(tmp_path: Path, body: str, message: str) -> None:
    assert str(_raises(_write(tmp_path, body))) == message


def test_two_letter_names_and_tokens_accepted(tmp_path: Path) -> None:
    cfg = load_config(_write(tmp_path, 'owner_names = ["Jo", "Al Li"]\n'))
    assert cfg.owner_names == ("Jo", "Al Li")
    assert cfg.pii_terms() == ("Jo", "Al Li", "Al", "Li")


def test_pii_terms_dedup_uses_upper_case_folding() -> None:
    # "Groß".upper() == "GROSS"; lower() would keep both spellings.
    cfg = Config(("Groß",), ("GROSS",), Path("d"), Path("r"))
    assert cfg.pii_terms() == ("Groß",)


@pytest.mark.parametrize("name", ["YOUR NAME", "your name", "  Your   Name "])
def test_placeholder_owner_name_rejected(tmp_path: Path, name: str) -> None:
    err = _raises(_write(tmp_path, f'owner_names = ["{name}"]\n'))
    assert str(err) == "owner_names still has the example placeholder"


def test_placeholder_among_real_names_rejected(tmp_path: Path) -> None:
    body = 'owner_names = ["Jane Doe", "Your Name"]\n'
    assert "placeholder" in str(_raises(_write(tmp_path, body)))
