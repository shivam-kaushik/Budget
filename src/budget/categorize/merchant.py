import re

PROVINCES = frozenset(
    {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
)
_BRACKET = re.compile(r"\[[A-Z]+\]")
_HASH = re.compile(r"#\S*")
_DIGITS = re.compile(r"\d+")


def _drop_provinces(words: list[str]) -> list[str]:
    while words and words[-1] in PROVINCES:
        words = words[:-1]
    return words


def merchant_key(desc: str) -> str:
    # Substitute a space (not "") so removal can't splice new tokens together.
    s = _HASH.sub(" ", _BRACKET.sub(" ", desc.replace("*", " ")))
    words = [w for w in s.split() if not _DIGITS.fullmatch(w)]
    # Re-drop after truncation: cutting to 3 words can expose a province (idempotence).
    words = _drop_provinces(_drop_provinces(words)[:3])
    return " ".join(words) or "UNKNOWN"
