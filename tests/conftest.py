import os
from contextlib import closing
from pathlib import Path

import pytest
from factories import API_SEED
from hypothesis import settings

from budget.config import Config
from budget.store.db import connect, insert_txns

settings.register_profile("dev", max_examples=200)
settings.register_profile("thorough", max_examples=5000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))


@pytest.fixture
def tmp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "budget.db"


@pytest.fixture
def tmp_rules_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "rules.json"


@pytest.fixture
def api_cfg(tmp_db_path: Path, tmp_rules_path: Path) -> Config:
    return Config(("TEST HOLDER",), (), tmp_db_path, tmp_rules_path)


@pytest.fixture
def seeded_cfg(api_cfg: Config) -> Config:
    with closing(connect(api_cfg.db_path)) as conn:
        insert_txns(conn, API_SEED)
    return api_cfg
