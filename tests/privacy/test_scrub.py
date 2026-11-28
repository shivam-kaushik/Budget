import random
import re

import pytest
from factories import CANARIES, luhn_card
from hypothesis import assume, given
from hypothesis import strategies as st
from scrub_cases import CASES

from budget.privacy.guard import PiiHit, find_pii, name_re
from budget.privacy.scrub import P2P_RE, ScrubResult, scrub

TOKENS = "[CARD] [EMAIL] [PHONE] [POSTAL] [NUM] E-TRANSFER [PERSON]"


def _no_p2p(text: str) -> bool:
    return not P2P_RE.search(" ".join(text.upper().split()))


def test_table_size() -> None:
    assert len(CASES) >= 150


@pytest.mark.parametrize(("text", "names", "expected", "kinds"), CASES)
def test_scrub_table(
    text: str, names: list[str], expected: str, kinds: frozenset[str]
) -> None:
    assert scrub(text, names) == ScrubResult(expected, kinds)


def test_owner_name_inside_merchant() -> None:
    assert scrub("PAYPAL *Shivam K", ["Shivam"]).text == "PAYPAL *[PERSON] K"


def test_blank_name_ignored() -> None:
    assert scrub("UBER EATS", ["  ", "\t\n"]) == ScrubResult("UBER EATS", frozenset())


def test_name_matching_token_terminates() -> None:
    # A token-vocabulary name can never be scrubbed; the guard still flags it.
    out = scrub("PERSON", ["person"])
    assert find_pii(out.text, ["person"])


def test_name_case_folded() -> None:
    assert scrub("gross markt", ["Groß"]).text == "[PERSON] MARKT"


def test_scrub_on_all_canaries() -> None:
    names = [CANARIES["name"], "QZXCANARY"]
    for value in CANARIES.values():
        out = scrub(f"SHOP {value} END", names).text
        assert value.upper() not in out
    joined = scrub(" ".join(CANARIES.values()), names).text
    for value in CANARIES.values():
        assert value.upper() not in joined


@st.composite
def cards(draw: st.DrawFn) -> str:
    rng = random.Random(draw(st.integers(0, 2**32)))  # noqa: S311
    card = luhn_card(rng, draw(st.integers(13, 19)))
    sep = draw(st.sampled_from(["", " ", "-", ".", "  "]))
    size = draw(st.integers(1, 6))
    return sep.join(card[i : i + size] for i in range(0, len(card), size))


phones = st.sampled_from(
    [
        "{a}-{b}-{c}",
        "({a}) {b}-{c}",
        "{a}.{b}.{c}",
        "{a}{b}{c}",
        "+1 {a} {b} {c}",
        "1-{a}-{b}-{c}",
    ]
).flatmap(
    lambda f: st.tuples(
        st.from_regex(r"[0-9]{3}", fullmatch=True),
        st.from_regex(r"[0-9]{3}", fullmatch=True),
        st.from_regex(r"[0-9]{4}", fullmatch=True),
    ).map(lambda t: f.format(a=t[0], b=t[1], c=t[2]))
)
emails = st.from_regex(
    r"[a-z]{1,8}(\.[a-z]{1,5})?@[a-z]{1,8}\.[a-z]{2,3}", fullmatch=True
)
postals = st.from_regex(r"[A-Za-z][0-9][A-Za-z][ -]?[0-9][A-Za-z][0-9]", fullmatch=True)
digit_runs = st.from_regex(r"[0-9]{6,9}", fullmatch=True)
masked = st.from_regex(r"[Xx*•·]{2,6}[ -]?[0-9]{2,4}", fullmatch=True)
digit_groups = st.from_regex(r"[0-9]{1,5}", fullmatch=True)
seps = st.sampled_from(["", " ", "-", ".", "\t", "\n"])


def _ok_name(n: str) -> bool:
    return bool(n.split()) and not name_re(n).search(TOKENS)


plain_names = st.from_regex(r"[A-Za-z]{2,8}( [A-Za-z]{2,8})?", fullmatch=True)
names_st = st.lists(
    st.one_of(plain_names, st.text(min_size=2, max_size=8)).filter(_ok_name),
    max_size=3,
)


@st.composite
def dirty(draw: st.DrawFn) -> tuple[str, list[str]]:
    names = draw(names_st)
    pieces = [st.text(max_size=10), cards(), phones, emails, postals, digit_runs]
    pieces += [masked, digit_groups, seps]
    if names:
        pieces.append(st.sampled_from(names))
    parts = draw(st.lists(st.one_of(*pieces), max_size=12))
    return "".join(parts), names


@given(dirty())
def test_scrub_output_passes_guard(case: tuple[str, list[str]]) -> None:
    text, names = case
    assert find_pii(scrub(text, names).text, names) == []


@given(dirty())
def test_scrub_idempotent(case: tuple[str, list[str]]) -> None:
    text, names = case
    once = scrub(text, names).text
    assert scrub(once, names).text == once


@given(st.text(), names_st)
def test_scrub_never_raises_and_returns_upper(text: str, names: list[str]) -> None:
    out = scrub(text, names).text
    assert out == out.upper()
    assert out == " ".join(out.split())


filler = st.from_regex(r"[A-WYZ]{1,8}", fullmatch=True)
KIND_STRATEGIES = {
    "card": cards(),
    "email": emails,
    "phone": phones,
    "postal": postals,
    "digits": digit_runs,
    "person": st.just("QZXCANARY"),
}


@given(
    st.lists(st.sampled_from(sorted(KIND_STRATEGIES)), min_size=1, max_size=6),
    st.data(),
)
def test_scrub_removed_kinds_match(kinds: list[str], data: st.DataObject) -> None:
    parts = [data.draw(filler)]
    for k in kinds:
        parts += [data.draw(KIND_STRATEGIES[k]), data.draw(filler)]
    text = " ".join(parts)
    assume(_no_p2p(text))
    out = scrub(text, ["QZXCANARY"])
    assert set(kinds) <= out.removed


@given(st.lists(st.from_regex(r"[A-Z]{3,10}", fullmatch=True), min_size=1, max_size=6))
def test_scrub_keeps_plain_merchant(words: list[str]) -> None:
    text = " ".join(words)
    assume(_no_p2p(text))
    assert scrub(text, []) == ScrubResult(text, frozenset())


@given(
    st.sampled_from(["XX", "**", "***", "XXXX", "••••", "xx", "··"]),
    st.sampled_from(["", " ", "-", "  "]),
    st.integers(0, 2**32),
    st.integers(13, 19),
    st.sampled_from(["", " ", "-", "."]),
    st.integers(1, 6),
)
def test_masked_prefix_never_shields_full_card(
    mask: str, gap: str, seed: int, n: int, sep: str, size: int
) -> None:
    card = luhn_card(random.Random(seed), n)  # noqa: S311
    body = sep.join(card[i : i + size] for i in range(0, n, size))
    digits = re.sub(r"\D", "", scrub(f"AMAZON {mask}{gap}{body}", []).text)
    assert not any(card[i : i + 8] in digits for i in range(n - 7))


OWNER = ["Shivam Kaushik"]
TERMS = ["Shivam Kaushik", "Shivam", "Kaushik"]
GLUED = [
    ("shivam_kaushik", "[PERSON]"),
    ("VENMO SHIVAM_K", "VENMO [PERSON]_K"),
    ("SHIVAM2024", "[PERSON]2024"),
    ("PAYPAL *SHIVAMKAUSHIK", "PAYPAL *[PERSON]"),
    ("SHIVAM9KAUSHIK", "[PERSON]"),
    ("SHIVAM.KAUSHIK", "[PERSON]"),
]


@pytest.mark.parametrize(("text", "expected"), GLUED)
def test_glued_owner_name(text: str, expected: str) -> None:
    assert find_pii(text, TERMS) == [PiiHit("name")]
    out = scrub(text, TERMS).text
    assert out == expected
    assert find_pii(out, TERMS) == []


def test_accented_name_glued() -> None:
    out = scrub("PAY_JOSÉ_GARCÍA", ["José García"]).text
    assert out == "PAY_[PERSON]"
    assert find_pii("XJOSÉX", ["José"]) == []  # letters on either edge: no match
    assert find_pii("1JOSÉ_", ["José"]) == [PiiHit("name")]


def test_letter_edges_still_protect_merchants() -> None:
    assert scrub("ANNAPOLIS MALL", ["Ann"]).text == "ANNAPOLIS MALL"


@given(st.sampled_from(["", "_", "1", "99", ".", " ", "-"]), st.booleans())
def test_name_joined_property(sep: str, lower: bool) -> None:
    text = f"X {'Shivam' + sep + 'Kaushik'} Y"
    text = text.lower() if lower else text
    out = scrub(text, OWNER).text
    assert out == "X [PERSON] Y"
    assert find_pii(out, OWNER) == []


@given(st.sampled_from(["", "_", "1", "2024", "-"]), st.sampled_from(["", "_", "7"]))
def test_name_digit_adjacent_property(pre: str, post: str) -> None:
    out = scrub(f"A {pre}SHIVAM{post} B", ["Shivam"]).text
    assert "SHIVAM" not in out
    assert find_pii(out, ["Shivam"]) == []
    assert scrub(out, ["Shivam"]).text == out
