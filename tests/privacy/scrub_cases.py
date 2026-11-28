"""Scrub table: (input, names, expected_output, expected_kinds)."""

Case = tuple[str, list[str], str, frozenset[str]]

NONE: frozenset[str] = frozenset()
P2P_OUT = "E-TRANSFER [PERSON]"
PERSON = frozenset({"person"})
CARD = frozenset({"card"})
EMAIL = frozenset({"email"})
PHONE = frozenset({"phone"})
POSTAL = frozenset({"postal"})
DIGITS = frozenset({"digits"})

P2P_KEYWORDS = ["INTERAC", "E-TRANSFER", "ETRANSFER", "E-TRF", "SEND MONEY"]

P2P_CASES: list[Case] = [
    (variant, [], P2P_OUT, PERSON)
    for kw in P2P_KEYWORDS
    for variant in [
        kw,
        kw.lower(),
        kw.title(),
        f"{kw} TO JOHN DOE",
        f"recv {kw.lower()} from jane 416-555-0199",
    ]
] + [
    ("Interac e-Transfer", [], P2P_OUT, PERSON),
    (
        "INTERAC E-TRANSFER TO QZXCANARY VLMTEST canary.qzx@example.com 416-555-0199",
        ["QZXCANARY VLMTEST"],
        P2P_OUT,
        PERSON,
    ),
    ("send   money", [], P2P_OUT, PERSON),
    ("SEND\tMONEY", [], P2P_OUT, PERSON),
    ("e-trf 123456", [], P2P_OUT, PERSON),
    ("E-TRANSFER [PERSON]", [], P2P_OUT, PERSON),
    ("SEND E-TFR ***ABC JANE", [], P2P_OUT, PERSON),
    ("E TRANSFER JANE DOE", [], P2P_OUT, PERSON),
    ("e-tfr jane", [], P2P_OUT, PERSON),
    ("E TFR 123", [], P2P_OUT, PERSON),
    ("e trf", [], P2P_OUT, PERSON),
    ("ETFR", [], P2P_OUT, PERSON),
    ("ROYAL E TRF", [], P2P_OUT, PERSON),
    ("123456E TRF", [], P2P_OUT, PERSON),
]

PLAIN = [
    "COSTCO WHOLESALE #535",
    "UBER* EATS",
    "AMAZON.CA",
    "TIM HORTONS 1234",
    "PRESTO ETIK",
    "SHOPPERS DRUG MART #1234",
    "LCBO/RAO #0217",
    "NETFLIX.COM",
    "STARBUCKS 0412",
    "SHELL C01234",
    "PETRO-CANADA 1234",
    "WAL-MART #3045",
    "DOLLARAMA #123",
    "IKEA NORTH YORK",
    "APPLE.COM/BILL",
    "GOOGLE *YOUTUBE",
    "MCDONALD'S #40123",
    "A&W 1234",
    "CINEPLEX 7890",
    "BELL CANADA",
    "ROGERS WIRELESS",
    "TTC PRESTO",
    "UBER *TRIP",
    "PIZZA PIZZA 12",
    "LOBLAWS 1001",
    "WINNERS #208",
    "HOME DEPOT 7001",
    "CANADIAN TIRE #0123",
    "SUBWAY 45678",
    "PAYMENT THANK YOU",
]

PLAIN_CASES: list[Case] = (
    [(m, [], m, NONE) for m in PLAIN]
    + [(m.lower(), [], m, NONE) for m in PLAIN[:15]]
    + [
        ("  uber   eats  ", [], "UBER EATS", NONE),
        ("tim\thortons\n1234", [], "TIM HORTONS 1234", NONE),
        ("STORE 1234", [], "STORE 1234", NONE),
        ("#12345", [], "#12345", NONE),
        ("UNIT 0042", [], "UNIT 0042", NONE),
        ("123-456", [], "123-456", NONE),
    ]
)

MASKED_CASES: list[Case] = [
    ("AMAZON.CA XXXX1234", [], "AMAZON.CA [CARD]", CARD),
    ("CARD ****-1234", [], "CARD [CARD]", CARD),
    ("ref xx 99", [], "REF [CARD]", CARD),
    ("XX12", [], "[CARD]", CARD),
    ("**** 5678 PAYMENT", [], "[CARD] PAYMENT", CARD),
    ("xxxx-0001 visa", [], "[CARD] VISA", CARD),
    ("ENDING IN ***123", [], "ENDING IN [CARD]", CARD),
    ("X*X* 4321", [], "[CARD]", CARD),
    ("••••1234", [], "[CARD]", CARD),
    ("·· 99 REFUND", [], "[CARD] REFUND", CARD),
    ("XXXX12345678", [], "XXXX[NUM]", DIGITS),
    ("AMAZON XX 4111 1111 1111 1111", [], "AMAZON XX [CARD]", CARD),
    ("**** 4532 0151 1283 0366", [], "**** [CARD]", CARD),
]

FULL_CARD_CASES: list[Case] = [
    ("4111111111111111", [], "[CARD]", CARD),
    ("PAY 4111 1111 1111 1111", [], "PAY [CARD]", CARD),
    ("4111-1111-1111-1111 REFUND", [], "[CARD] REFUND", CARD),
    ("4111.1111.1111.1111", [], "[CARD]", CARD),
    ("378282246310005", [], "[CARD]", CARD),
    ("AMEX 3782 822463 10005", [], "AMEX [CARD]", CARD),
    ("3714-496353-98431", [], "[CARD]", CARD),
    ("5555555555554444", [], "[CARD]", CARD),
    ("MC 5105 1051 0510 5100", [], "MC [CARD]", CARD),
    ("amazon 4012888888881881 x", [], "AMAZON [CARD] X", CARD),
    ("4539 1488 0343 6467", [], "[CARD]", CARD),
    ("6011111111111117", [], "[CARD]", CARD),
    ("4222222222222", [], "[CARD]", CARD),
    ("12 4111 1111 1111 1111", [], "12 [CARD]", CARD),
]

DIGIT_CASES: list[Case] = [
    ("4111111111111112", [], "[NUM]", DIGITS),
    ("TXN 4111111111111112 OK", [], "TXN [NUM] OK", DIGITS),
    ("4111 1111 1111 1112", [], "4111 1111 1111 1112", NONE),
    ("123456", [], "[NUM]", DIGITS),
    ("ORDER 1234567", [], "ORDER [NUM]", DIGITS),
    ("AIR CANADA 01412345678", [], "AIR CANADA [NUM]", DIGITS),
    ("TXN 12345678 OK", [], "TXN [NUM] OK", DIGITS),
    ("REF 8800112233", [], "REF [PHONE]", PHONE),
]

EMAIL_CASES: list[Case] = [
    ("canary.qzx@example.com", [], "[EMAIL]", EMAIL),
    ("PAYPAL john@doe.ca", [], "PAYPAL [EMAIL]", EMAIL),
    ("Contact: a.b+c@mail.example.org now", [], "CONTACT: [EMAIL] NOW", EMAIL),
    ("foo@bar.com, thanks", [], "[EMAIL] THANKS", EMAIL),
    ("x@y.z", [], "[EMAIL]", EMAIL),
    ("user@localhost", [], "USER@LOCALHOST", NONE),
    ("AT&T @ STORE", [], "AT&T @ STORE", NONE),
]

PHONE_CASES: list[Case] = [
    ("416-555-0199", [], "[PHONE]", PHONE),
    ("CALL (416) 555-0199", [], "CALL [PHONE]", PHONE),
    ("416.555.0199 SUPPORT", [], "[PHONE] SUPPORT", PHONE),
    ("4165550199", [], "[PHONE]", PHONE),
    ("+1 416 555 0199", [], "[PHONE]", PHONE),
    ("1-800-555-0100 HELP", [], "[PHONE] HELP", PHONE),
]

POSTAL_CASES: list[Case] = [
    ("M5V 3L9", [], "[POSTAL]", POSTAL),
    ("m5v3l9", [], "[POSTAL]", POSTAL),
    ("TORONTO ON M5V-3L9", [], "TORONTO ON [POSTAL]", POSTAL),
    ("K1A 0B1 OTTAWA", [], "[POSTAL] OTTAWA", POSTAL),
    ("H2X1Y4", [], "[POSTAL]", POSTAL),
]

MULTI_CASES: list[Case] = [
    (
        "John Doe 4111111111111111 john@doe.com 416-555-0199 M5V 3L9",
        ["John Doe"],
        "[PERSON] [CARD] [EMAIL] [PHONE] [POSTAL]",
        frozenset({"person", "card", "email", "phone", "postal"}),
    ),
    (
        "REF 123456 XXXX9876 a@b.co",
        [],
        "REF [NUM] [CARD] [EMAIL]",
        frozenset({"digits", "card", "email"}),
    ),
    (
        "QZXCANARY VLMTEST 77 QZXCANARY STREET",
        ["QZXCANARY VLMTEST", "QZXCANARY"],
        "[PERSON] 77 [PERSON] STREET",
        PERSON,
    ),
]

UNICODE_CASES: list[Case] = [
    ("CAFÉ ÉTÉ", [], "CAFÉ ÉTÉ", NONE),
    ("café été", [], "CAFÉ ÉTÉ", NONE),
    ("MÜNCHEN BÄCKEREI", [], "MÜNCHEN BÄCKEREI", NONE),
    ("straße", [], "STRASSE", NONE),
    ("東京 ラーメン", [], "東京 ラーメン", NONE),
    ("łódź kawiarnia", [], "ŁÓDŹ KAWIARNIA", NONE),
    ("crème brûlée 12", [], "CRÈME BRÛLÉE 12", NONE),
]

EMPTY_CASES: list[Case] = [
    ("", [], "", NONE),
    ("   ", [], "", NONE),
    ("\t\n", [], "", NONE),
]

TOKEN_CASES: list[Case] = [
    ("[CARD]", [], "[CARD]", NONE),
    ("AMAZON.CA [CARD]", [], "AMAZON.CA [CARD]", NONE),
    ("[EMAIL] [PHONE]", [], "[EMAIL] [PHONE]", NONE),
    ("[POSTAL]", [], "[POSTAL]", NONE),
    ("[NUM]", [], "[NUM]", NONE),
    ("[PERSON]", [], "[PERSON]", NONE),
    ("[card] lower", [], "[CARD] LOWER", NONE),
]

NAME_CASES: list[Case] = [
    ("PAYPAL *Shivam K", ["Shivam"], "PAYPAL *[PERSON] K", PERSON),
    ("shivam kaushik amazon", ["Shivam Kaushik"], "[PERSON] AMAZON", PERSON),
    ("SHIVAM-KAUSHIK", ["Shivam Kaushik"], "[PERSON]", PERSON),
    ("SHIVAMS STORE", ["Shivam"], "SHIVAMS STORE", NONE),
    ("A B C", ["A"], "A B C", NONE),
    ("JO'S DINER", ["Jo"], "[PERSON]'S DINER", PERSON),
    ("MARIA LOPEZ", ["maria", "lopez"], "[PERSON] [PERSON]", PERSON),
]

CASES: list[Case] = (
    P2P_CASES
    + PLAIN_CASES
    + MASKED_CASES
    + FULL_CARD_CASES
    + DIGIT_CASES
    + EMAIL_CASES
    + PHONE_CASES
    + POSTAL_CASES
    + MULTI_CASES
    + UNICODE_CASES
    + EMPTY_CASES
    + TOKEN_CASES
    + NAME_CASES
)
