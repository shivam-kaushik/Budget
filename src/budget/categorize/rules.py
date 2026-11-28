import json
import os
import re
import tempfile
from collections.abc import Mapping
from pathlib import Path

from budget.categorize.defaults import BANK_CATEGORY_MAP, DEFAULT_RULES
from budget.models import Category


def load_user_rules(path: Path) -> dict[str, Category]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rules = {str(k): Category(v) for k, v in data.items()}
    except FileNotFoundError:
        return {}
    except (ValueError, AttributeError):
        rules = None
    # Raised outside the except so no content-bearing context chains (P5).
    if rules is None:
        raise ValueError("invalid rules file")
    return rules


def save_user_rule(path: Path, merchant: str, category: Category) -> None:
    rules = load_user_rules(path)
    rules[merchant] = category
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".rules-")  # mode 0o600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(
                {k: v.value for k, v in rules.items()}, f, sort_keys=True, indent=2
            )
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def categorize(
    desc: str,
    merchant: str,
    bank_category: str | None,
    user_rules: Mapping[str, Category],
) -> Category:
    if merchant in user_rules:
        return user_rules[merchant]
    for pattern, cat in DEFAULT_RULES:
        if pattern.search(desc):
            return cat
    if bank_category is not None:
        low = bank_category.lower()
        for kw, cat in BANK_CATEGORY_MAP:
            # Word start only: "Heating" must not hit "eating".
            if re.search(rf"(?<![a-z]){re.escape(kw)}", low):
                return cat
    return Category.UNCATEGORIZED
