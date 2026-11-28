import tomllib
from dataclasses import dataclass
from importlib.resources import files
from typing import Any, Literal

_OPTIONAL = {"category_column", "status_column"}
_REQUIRED = {
    "name",
    "encoding",
    "skip_lines",
    "date_column",
    "date_format",
    "description_column",
    "amount_column",
    "charge_sign",
    "skip_statuses",
}


@dataclass(frozen=True)
class Profile:
    name: str
    encoding: str
    skip_lines: int
    date_column: str
    date_format: str
    description_column: str
    amount_column: str
    charge_sign: Literal[1, -1]
    category_column: str | None
    status_column: str | None
    skip_statuses: frozenset[str]  # upper-cased


def _validate(d: dict[str, Any]) -> None:
    strs = ["name", "encoding", "date_column", "date_format", "description_column"]
    strs += ["amount_column", *(k for k in _OPTIONAL if k in d)]
    sk, ss = d["skip_lines"], d["skip_statuses"]
    ok = (
        all(isinstance(d[k], str) for k in strs)
        and type(sk) is int
        and sk >= 0
        and type(d["charge_sign"]) is int
        and d["charge_sign"] in (1, -1)
        and isinstance(ss, list)
        and all(isinstance(x, str) for x in ss)
    )
    if not ok:
        raise ValueError("invalid profile value")  # never echo values


def profile_from_toml(text: str) -> Profile:
    d = tomllib.loads(text)
    if d.keys() - _REQUIRED - _OPTIONAL:
        raise ValueError("unknown profile key")
    if _REQUIRED - d.keys():
        raise ValueError("missing profile key")
    _validate(d)
    d["skip_statuses"] = frozenset(s.strip().upper() for s in d["skip_statuses"])
    return Profile(**{"category_column": None, "status_column": None, **d})


def load_profiles() -> list[Profile]:
    return [
        profile_from_toml(f.read_text("utf-8"))
        for f in sorted(
            (files("budget.parsers") / "profiles").iterdir(), key=lambda f: f.name
        )
        if f.name.endswith(".toml")
    ]
