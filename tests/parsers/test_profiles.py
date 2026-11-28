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
