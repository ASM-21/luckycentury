"""Shared fixtures.

Source files are read from the cache directory. Set ``LUCKYCENTURY_DATA_DIR`` or run
``luckycentury fetch`` first. Tests that need a source file are marked ``network`` only
if the file is absent, so a warm cache runs the whole suite offline.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from luckycentury.panel import build_panel
from luckycentury.registry import SOURCES


def _cache_dir() -> Path:
    return Path(os.environ.get("LUCKYCENTURY_DATA_DIR", Path.home() / ".cache" / "luckycentury"))


def _require(key: str) -> Path:
    path = SOURCES[key].path(_cache_dir())
    if not path.exists():
        pytest.skip(f"{path} not cached; run `luckycentury fetch {key}` first")
    return path


@pytest.fixture(scope="session")
def cache_dir() -> Path:
    return _cache_dir()


@pytest.fixture(scope="session")
def shiller_csv() -> Path:
    return _require("shiller_csv")


@pytest.fixture(scope="session")
def shiller_xls() -> Path:
    return _require("shiller_xls")


@pytest.fixture(scope="session")
def jst_xlsx() -> Path:
    return _require("jst")


@pytest.fixture(scope="session")
def rore_parquet() -> Path:
    return _require("rore")


@pytest.fixture(scope="session")
def goyal_welch_xlsx() -> Path:
    return _require("goyal_welch")


@pytest.fixture(scope="session")
def panel(shiller_csv, jst_xlsx, goyal_welch_xlsx, cache_dir):
    return build_panel(cache_dir=cache_dir)


@pytest.fixture(scope="session")
def mortgage_csv() -> Path:
    return _require("mortgage30us")
