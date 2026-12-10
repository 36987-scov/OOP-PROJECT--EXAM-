"""Tests for src/models.py. Run all tests with:  python -m pytest -v"""

import pytest

from src.exceptions import InvalidLocationError
from src.models import Location


def test_valid_location_is_created():
    gulu = Location("Gulu", 2.78, 32.30)
    assert gulu.name == "Gulu"
    assert gulu.latitude == 2.78


def test_latitude_outside_uganda_is_rejected():
    # Juba's longitude (31.58) is inside the box, so only the latitude fails.
    with pytest.raises(InvalidLocationError, match="Latitude"):
        Location("Juba", 4.85, 31.58)


def test_longitude_outside_uganda_is_rejected():
    # Nairobi's latitude (-1.29) is inside the box, so only the longitude fails.
    with pytest.raises(InvalidLocationError, match="Longitude"):
        Location("Nairobi", -1.29, 36.82)


@pytest.mark.parametrize("bad_value", ["abc", None, float("nan")])
def test_non_numeric_coordinate_raises_our_own_error(bad_value):
    with pytest.raises(InvalidLocationError):
        Location("Gulu", bad_value, 32.30)


def test_blank_name_is_rejected():
    with pytest.raises(InvalidLocationError):
        Location("   ", 2.78, 32.30)

