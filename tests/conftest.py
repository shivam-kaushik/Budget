import os
from pathlib import Path

import pytest
from hypothesis import settings

settings.register_profile("dev", max_examples=200)
settings.register_profile("thorough", max_examples=5000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))


@pytest.fixture
def tmp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "budget.db"


@pytest.fixture
def tmp_rules_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "rules.json"
