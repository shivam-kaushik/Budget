import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_KEYS = {"owner_names", "deny_terms", "db_path", "rules_path"}
# Terms equal to a scrub token would re-match the token itself.
_TOKEN_WORDS = {"CARD", "EMAIL", "PHONE", "POSTAL", "NUM", "PERSON"}
_TOKEN_WORDS |= {"E-TRANSFER", "TRANSFER"}


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    owner_names: tuple[str, ...]
    deny_terms: tuple[str, ...]
    db_path: Path
    rules_path: Path

    def pii_terms(self) -> tuple[str, ...]:
        """Full names, then each name token (>=2 chars), then deny terms."""
        tokens = [
            t
            for n in self.owner_names
            for t in n.split()
            if len(t) >= 2 and t.upper() not in _TOKEN_WORDS
        ]
        seen: dict[str, str] = {}
        for term in (*self.owner_names, *tokens, *self.deny_terms):
            seen.setdefault(term.upper(), term)
        return tuple(seen.values())


def _terms(value: Any) -> tuple[str, ...] | None:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        return None
    out = tuple(v.strip() for v in value)
    if any(len(v) < 2 or v.upper() in _TOKEN_WORDS for v in out):
        return None
    return out


def _parse(path: Path) -> Config | str:
    """Returns an error message instead of raising, so no context chains (P5)."""
    try:
        d = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return f"config file not found: {path} (set it with --config PATH)"
    except (tomllib.TOMLDecodeError, UnicodeDecodeError):
        return "config file is not valid TOML"
    if d.keys() - _KEYS:
        return "unknown config key"
    names = _terms(d.get("owner_names"))
    deny = _terms(d.get("deny_terms", []))
    if not names:
        return "owner_names must be a non-empty list of names"
    if any(" ".join(n.upper().split()) == "YOUR NAME" for n in names):
        return "owner_names still has the example placeholder"
    if deny is None:
        return "invalid deny_terms"
    paths = [d.get("db_path", "data/budget.db"), d.get("rules_path", "data/rules.json")]
    if not all(isinstance(p, str) for p in paths):
        return "db_path and rules_path must be strings"
    db, rules = (path.parent / p for p in paths)
    return Config(names, deny, db, rules)


def load_config(path: Path) -> Config:
    result = _parse(path)
    if isinstance(result, str):
        raise ConfigError(result)
    return result
