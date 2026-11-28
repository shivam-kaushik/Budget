import re

from budget.models import Category as C

# (category, keywords) in priority order; first match wins. "UBER EATS" (Dining)
# precedes plain "UBER" (Transit) on purpose.
_KEYWORDS: list[tuple[C, list[str]]] = [
    (
        C.GROCERIES,
        [
            "LOBLAWS",
            "NO FRILLS",
            "METRO",
            "SOBEYS",
            "FRESHCO",
            "FOOD BASICS",
            "FARM BOY",
            "WHOLE FOODS",
            "T&T",
            "SUPERSTORE",
            "ZEHRS",
            "FORTINOS",
            "VALU-MART",
            "COSTCO",
            "INSTACART",
            "LONGO",
        ],
    ),
    (
        C.DINING,
        [
            "UBER EATS",
            "UBEREATS",
            "DOORDASH",
            "SKIP THE DISHES",
            "SKIPTHEDISHES",
            "TIM HORTONS",
            "STARBUCKS",
            "MCDONALD",
            "A&W",
            "SUBWAY",
            "PIZZA",
            "RESTAURANT",
            "CAFE",
            "COFFEE",
            "SUSHI",
            "BURGER",
            "CHIPOTLE",
            "POPEYES",
            "WENDY",
            "KFC",
            "HARVEY'S",
        ],
    ),
    (
        C.TRANSIT,
        [
            "UBER",
            "LYFT",
            "PRESTO",
            "TTC",
            "GO TRANSIT",
            "VIA RAIL",
            "OC TRANSPO",
            "TRANSLINK",
            "COMPASS",
        ],
    ),
    (
        C.CAR_GAS,
        [
            "PETRO-CANADA",
            "PETRO CANADA",
            "ESSO",
            "SHELL",
            "PIONEER",
            "ULTRAMAR",
            "HUSKY",
            "CANADIAN TIRE GAS",
            "GAS BAR",
            "PARKING",
            "IMPARK",
            "GREEN P",
            "407 ETR",
            "COSTCO GAS",
        ],
    ),
    (
        C.SUBSCRIPTIONS,
        [
            "NETFLIX",
            "SPOTIFY",
            "DISNEY PLUS",
            "DISNEYPLUS",
            "CRAVE",
            "APPLE.COM/BILL",
            "APPLE COM BILL",
            "YOUTUBE",
            "AMAZON PRIME",
            "PRIME VIDEO",
            "AUDIBLE",
            "PATREON",
            "ADOBE",
            "ICLOUD",
        ],
    ),
    (
        C.HEALTH,
        [
            "SHOPPERS DRUG MART",
            "REXALL",
            "PHARMACY",
            "PHARMA",
            "LONDON DRUGS",
            "DENTAL",
            "CLINIC",
            "PHYSIO",
            "OPTOMETRIST",
            "OPTOMETRY",
        ],
    ),
    (
        C.SHOPPING,
        [
            "AMAZON",
            "AMZN",
            "WALMART",
            "CANADIAN TIRE",
            "BEST BUY",
            "IKEA",
            "WINNERS",
            "HOMESENSE",
            "DOLLARAMA",
            "HOME DEPOT",
            "STAPLES",
            "SEPHORA",
            "UNIQLO",
            "H&M",
            "ZARA",
            "ETSY",
            "EBAY",
        ],
    ),
    (
        C.ENTERTAINMENT,
        [
            "CINEPLEX",
            "TICKETMASTER",
            "STEAM",
            "PLAYSTATION",
            "XBOX",
            "NINTENDO",
            "EVENTBRITE",
        ],
    ),
    (
        C.BILLS,
        [
            "ROGERS",
            "BELL CANADA",
            "BELL MOBILITY",
            "TELUS",
            "FIDO",
            "KOODO",
            "VIRGIN PLUS",
            "FREEDOM MOBILE",
            "HYDRO",
            "ENBRIDGE",
            "INSURANCE",
        ],
    ),
    (
        C.TRAVEL,
        [
            "AIR CANADA",
            "WESTJET",
            "PORTER",
            "FLAIR",
            "EXPEDIA",
            "AIRBNB",
            "BOOKING.COM",
            "HOTEL",
            "MARRIOTT",
            "HILTON",
        ],
    ),
]


# COSTCO GAS is fuel, not groceries.
_SUFFIX = {"COSTCO": r"(?![\s*]+GAS(?![A-Z]))"}


def _keyword_rule(words: list[str]) -> re.Pattern[str]:
    # Letter-only lookarounds (not \b) so "SHELL12345" matches but "SHELLS" doesn't.
    # A space also matches "*" (scrubbed text keeps it: "UBER* EATS").
    alt = "|".join(
        re.escape(w).replace("\\ ", r"[\s*]+") + _SUFFIX.get(w, "") for w in words
    )
    return re.compile(rf"(?<![A-Z])(?:{alt})(?![A-Z])")


DEFAULT_RULES: list[tuple[re.Pattern[str], C]] = [
    (re.compile(r"E-TRANSFER \[PERSON\]"), C.TRANSFERS),
    (
        re.compile(
            r"^PAYMENT\b|PAYMENT RECEIVED|PAYMENT.*THANK|THANK YOU.*PAYMENT"
            r"|PAIEMENT|ROGERS BANK PAYMENT"
        ),
        C.CARD_PAYMENT,
    ),
    *((_keyword_rule(kws), cat) for cat, kws in _KEYWORDS),
]

BANK_CATEGORY_MAP: list[tuple[str, C]] = [
    ("grocer", C.GROCERIES),
    ("restaurant", C.DINING),
    ("fast food", C.DINING),
    ("eating", C.DINING),
    ("transit", C.TRANSIT),
    ("transportation", C.TRANSIT),
    ("taxi", C.TRANSIT),
    ("utilit", C.BILLS),
    ("telecom", C.BILLS),
    ("cable", C.BILLS),
    ("gas", C.CAR_GAS),
    ("service station", C.CAR_GAS),
    ("automotive", C.CAR_GAS),
    ("parking", C.CAR_GAS),
    ("airline", C.TRAVEL),
    ("hotel", C.TRAVEL),
    ("travel", C.TRAVEL),
    ("lodging", C.TRAVEL),
    ("pharmac", C.HEALTH),
    ("drug", C.HEALTH),
    ("medical", C.HEALTH),
    ("dental", C.HEALTH),
    ("entertainment", C.ENTERTAINMENT),
    ("theat", C.ENTERTAINMENT),
    ("recreation", C.ENTERTAINMENT),
]
