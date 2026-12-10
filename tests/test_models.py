"""Tests for src/models.py. Run all tests with:  python -m pytest -v"""

import pytest

from src.exceptions import AnalysisError, InvalidCropError, InvalidLocationError
from src.models import (MARGINAL, SUITABLE, UNSUITABLE, Beans, Crop, Location, Maize,
                        Sorghum)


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


# --- Crops -----------------------------------------------------------------

def test_crop_cannot_be_created_directly():
    # Abstraction: Crop has an abstract method, so Python refuses to build one.
    with pytest.raises(TypeError):
        Crop("Rice", 450, 700, 4)


def test_crops_store_fao_water_needs():
    maize = Maize()
    assert (maize.name, maize.min_water_mm, maize.max_water_mm, maize.growing_months) \
        == ("Maize", 500, 800, 4)
    assert (Beans().min_water_mm, Beans().max_water_mm) == (300, 500)
    assert (Sorghum().min_water_mm, Sorghum().max_water_mm) == (450, 650)


def test_crop_properties_are_read_only():
    with pytest.raises(AttributeError):
        Maize().min_water_mm = 100


class _TestCrop(Crop):
    """A tiny concrete crop, so the base-class validation can be tested."""

    def assess_suitability(self, season_rainfall_mm):
        return self._rate(season_rainfall_mm, 0.1, 0.1)


@pytest.mark.parametrize("args", [
    ("", 100, 200, 3),           # blank name
    ("X", 200, 100, 3),          # minimum above maximum
    ("X", 0, 100, 3),            # zero minimum
    ("X", "a lot", 100, 3),      # not a number
    ("X", 100, 200, 0),          # zero months
    ("X", 100, 200, 13),         # more than a year
    ("X", 100, 200, 2.5),        # not a whole number
    ("X", 100, 200, True),       # bool is not a month count
])
def test_impossible_crop_is_rejected(args):
    with pytest.raises(InvalidCropError):
        _TestCrop(*args)


@pytest.mark.parametrize("rain, expected", [
    (400, UNSUITABLE),   # below 425 (= 500 x 0.85)
    (450, MARGINAL),     # a little short
    (500, SUITABLE),     # exactly the minimum
    (650, SUITABLE),
    (800, SUITABLE),     # exactly the maximum
    (950, MARGINAL),     # up to 1000 (= 800 x 1.25)
    (1100, UNSUITABLE),  # far too wet
])
def test_maize_ratings(rain, expected):
    assert Maize().assess_suitability(rain) == expected


@pytest.mark.parametrize("rain, expected", [
    (240, UNSUITABLE),   # below 255 (= 300 x 0.85)
    (280, MARGINAL),
    (400, SUITABLE),
    (530, MARGINAL),     # up to 550 (= 500 x 1.10)
    (600, UNSUITABLE),   # waterlogging risk
])
def test_beans_ratings(rain, expected):
    assert Beans().assess_suitability(rain) == expected


@pytest.mark.parametrize("rain, expected", [
    (300, UNSUITABLE),   # below 315 (= 450 x 0.70)
    (350, MARGINAL),     # drought tolerant: still Marginal
    (500, SUITABLE),
    (800, SUITABLE),     # up to 812.5 (= 650 x 1.25) is still fine
    (2000, MARGINAL),    # never Unsuitable for too much rain
])
def test_sorghum_ratings(rain, expected):
    assert Sorghum().assess_suitability(rain) == expected


def test_same_rainfall_gives_different_ratings_polymorphism():
    # One call, three different rules: 560 mm is fine for maize and sorghum
    # but too wet for beans.
    ratings = {crop.name: crop.assess_suitability(560) for crop in [Maize(), Beans(), Sorghum()]}
    assert ratings == {"Maize": SUITABLE, "Beans": UNSUITABLE, "Sorghum": SUITABLE}


@pytest.mark.parametrize("bad_rain", [-1, "abc", None, float("nan")])
def test_impossible_rainfall_raises_our_own_error(bad_rain):
    with pytest.raises(AnalysisError):
        Maize().assess_suitability(bad_rain)

