from importlib.resources import files

import pytest

from budget.parsers.profiles import load_profiles, profile_from_toml

BASE = """
name = "x"
encoding = "utf-8"
skip_lines = 0
date_column = "D"
date_format = "%Y"
description_column = "De"
amount_column = "A"
charge_sign = 1
skip_statuses = []
"""


def test_load_profiles_names() -> None:
    assert {p.name for p in load_profiles()} == {"amex_ca", "rogers"}


def test_rogers_fields() -> None:
    p = {p.name: p for p in load_profiles()}["rogers"]
    assert p.skip_statuses == frozenset({"PENDING"})
    assert p.status_column == "Activity Status"


def test_profile_toml_rejects_unknown_keys() -> None:
    with pytest.raises(ValueError, match="unknown"):
        profile_from_toml(BASE + 'stray = "x"\n')


def test_profile_toml_rejects_missing_keys() -> None:
    with pytest.raises(ValueError, match="missing"):
        profile_from_toml(BASE.replace('name = "x"', ""))


def test_profile_toml_optional_defaults() -> None:
    p = profile_from_toml(BASE)
    assert p.category_column is None
    assert p.status_column is None


def test_profiles_are_packaged() -> None:
    names = {r.name for r in (files("budget.parsers") / "profiles").iterdir()}
    assert {"amex_ca.toml", "rogers.toml"} <= names


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("charge_sign = 1", "charge_sign = 2"),
        ("charge_sign = 1", "charge_sign = true"),
        ("charge_sign = 1", 'charge_sign = "1"'),
        ("skip_lines = 0", "skip_lines = -1"),
        ("skip_lines = 0", "skip_lines = false"),
        ('name = "x"', "name = 5"),
        ("skip_statuses = []", 'skip_statuses = "PENDING"'),
        ("skip_statuses = []", "skip_statuses = [1]"),
    ],
)
def test_profile_toml_rejects_bad_values(old: str, new: str) -> None:
    with pytest.raises(ValueError, match="invalid profile value"):
        profile_from_toml(BASE.replace(old, new))


def test_profile_toml_rejects_bad_optional_type() -> None:
    with pytest.raises(ValueError, match="invalid profile value"):
        profile_from_toml(BASE + "status_column = 3\n")


def test_profile_toml_accepts_negative_charge_sign() -> None:
    assert (
        profile_from_toml(
            BASE.replace("charge_sign = 1", "charge_sign = -1")
        ).charge_sign
        == -1
    )


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (BASE + 'stray = "x"\n', "unknown profile key"),
        (BASE.replace('name = "x"', ""), "missing profile key"),
        (BASE.replace("charge_sign = 1", "charge_sign = 2"), "invalid profile value"),
    ],
)
def test_profile_error_messages_exact(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=rf"^{message}$"):
        profile_from_toml(text)
