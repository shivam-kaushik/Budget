class ParseError(Exception):
    def __init__(self, row_number: int, column: str) -> None:
        super().__init__(
            f"could not parse {column} in row {row_number}"
        )  # no values (P5)


class UnknownFormatError(Exception):
    pass
