"""Shared fixtures for the ML tests. Run from the project root: pytest ml/tests -q"""

import sys
from pathlib import Path

import pytest

# Makes the "ml" package importable when pytest is started from any folder.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml.data_generation.generate_dataset import generate  # noqa: E402


# A small generated dataset (fast to train on), the same in every test run.
@pytest.fixture(scope="session")
def small_dataset():
    return generate(rows=3000, seed=11, scenario="baseline")


@pytest.fixture(scope="session")
def small_tariff_dataset():
    return generate(rows=3000, seed=12, scenario="tariff_hike")
