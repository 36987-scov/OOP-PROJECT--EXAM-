"""Tests for src/analysis.py. Run all tests with:  python -m pytest -v"""

from pathlib import Path

import pandas as pd
import pytest

from src.analysis import (AdvisoryGenerator, CropRating, Season, SeasonalRainfall,
                          SeasonDetector, SuitabilityAnalyser, UNMASeasonalOutlook)
from src.data_sources import CSVSource
from src.exceptions import AnalysisError, OutlookError
from src.models import MARGINAL, SUITABLE, UNSUITABLE, Beans, Location, Maize, Sorghum

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "chirps_monthly.csv"
OUTLOOK_FILE = DATA_FILE.with_name("unma_outlook.txt")


def make_rainfall(monthly_mm, years=(2000, 2001, 2002)):
    """Build a rainfall table where every year has the same 12 monthly values."""
    rows = [{"year": y, "month": m, "rainfall_mm": float(monthly_mm[m - 1])}
            for y in years for m in range(1, 13)]
    return pd.DataFrame(rows)


ONE_SEASON = [10, 10, 100, 150, 150, 150, 150, 150, 100, 10, 10, 10]    # Mar-Sep
TWO_SEASONS = [10, 10, 150, 150, 150, 10, 10, 10, 120, 120, 120, 10]    # Mar-May, Sep-Nov


# --- Season ----------------------------------------------------------------

def test_season_wraps_past_december():
    season = Season(11, 4)
    assert season.months == [11, 12, 1, 2]
    assert season.label == "Nov-Feb"
    assert 1 in season and 6 not in season


@pytest.mark.parametrize("start, length", [(0, 3), (13, 3), (3, 0), (3, 13), ("Mar", 3)])
def test_impossible_season_is_rejected(start, length):
    with pytest.raises(AnalysisError):
        Season(start, length)


# --- SeasonDetector ---------------------------------------------------------

def test_one_rainy_season_is_unimodal():
    detector = SeasonDetector(make_rainfall(ONE_SEASON))
    assert detector.seasons() == [Season(3, 7)]
    assert detector.detect_regime() == "unimodal"


def test_two_rainy_seasons_are_bimodal():
    detector = SeasonDetector(make_rainfall(TWO_SEASONS))
    assert detector.seasons() == [Season(3, 3), Season(9, 3)]
    assert detector.detect_regime() == "bimodal"


def test_season_across_new_year_is_found_once():
    wet_over_new_year = [150, 150, 10, 10, 10, 10, 10, 10, 10, 10, 150, 150]
    assert SeasonDetector(make_rainfall(wet_over_new_year)).seasons() == [Season(11, 4)]


def test_always_wet_and_always_dry():
    assert SeasonDetector(make_rainfall([200] * 12)).seasons() == [Season(1, 12)]
    dry = SeasonDetector(make_rainfall([5] * 12))
    assert dry.seasons() == [] and dry.detect_regime() == "dry"
    assert dry.next_season(6) is None


def test_next_season_wraps_to_next_year():
    detector = SeasonDetector(make_rainfall(TWO_SEASONS))
    assert detector.next_season(2) == Season(3, 3)
    assert detector.next_season(7) == Season(9, 3)
    assert detector.next_season(12) == Season(3, 3)   # December -> next March


def test_detector_needs_all_twelve_months():
    data = make_rainfall(ONE_SEASON)
    with pytest.raises(AnalysisError, match="12 months"):
        SeasonDetector(data[data["month"] != 7])


@pytest.mark.parametrize("bad", [pd.DataFrame(), pd.DataFrame({"year": [2000]}), "not a table"])
def test_detector_rejects_bad_input(bad):
    with pytest.raises(AnalysisError):
        SeasonDetector(bad)


# --- SeasonalRainfall -------------------------------------------------------

def test_totals_add_up_each_year():
    totals = SeasonalRainfall(make_rainfall(TWO_SEASONS)).totals(3, 3)
    assert list(totals) == [450.0, 450.0, 450.0]


def test_window_across_new_year_is_counted_under_its_start_year():
    # Nov-Feb: the last year (2002) has no Jan-Feb 2003, so it is left out.
    totals = SeasonalRainfall(make_rainfall(TWO_SEASONS)).totals(11, 4)
    assert list(totals.index) == [2000, 2001]


def test_outlook_picks_the_matching_third_of_years():
    # Six years with March totals 100, 200, ..., 600.
    rows = [{"year": 2000 + i, "month": 3, "rainfall_mm": 100.0 * (i + 1)} for i in range(6)]
    rain = SeasonalRainfall(pd.DataFrame(rows))
    assert rain.expected(3, 1) == 350.0                     # long-term average
    assert rain.expected(3, 1, "below normal") == 150.0     # driest third
    assert rain.expected(3, 1, "normal") == 350.0
    assert rain.expected(3, 1, "above normal") == 550.0     # wettest third


def test_unknown_outlook_is_rejected():
    with pytest.raises(AnalysisError):
        SeasonalRainfall(make_rainfall(ONE_SEASON)).expected(3, 3, "very wet")


# --- UNMASeasonalOutlook ----------------------------------------------------

def write(tmp_path, text):
    path = tmp_path / "outlook.txt"
    path.write_text(text, encoding="utf-8")
    return path


def test_outlook_file_is_read(tmp_path):
    outlook = UNMASeasonalOutlook(write(tmp_path, (
        "# a comment\n"
        "season: Sep-Dec 2026\n"
        "Gulu: Above Normal\n"
        "  Masaka :  below normal  \n"
    )))
    assert outlook.season_label == "Sep-Dec 2026"
    assert outlook.months == [9, 10, 11, 12]
    assert outlook.category_for("GULU") == "above normal"
    assert outlook.category_for("Masaka") == "below normal"
    assert outlook.category_for("Lira") is None
    assert outlook.covers(Season(9, 4)) and not outlook.covers(Season(3, 3))


def test_outlook_season_can_wrap_past_december(tmp_path):
    outlook = UNMASeasonalOutlook(write(tmp_path, "season: Nov-Feb\nGulu: normal\n"))
    assert outlook.months == [11, 12, 1, 2]


@pytest.mark.parametrize("text, problem", [
    ("Gulu: normal\n", "no 'season:'"),
    ("season: Sep-Dec\n", "no districts"),
    ("season: Sep-Dec\nGulu: very wet\n", "not one of"),
    ("season: September\nGulu: normal\n", "Sep-Dec"),
    ("season: Sep-Dec\nGulu normal\n", "name: value"),
])
def test_bad_outlook_file_is_rejected(tmp_path, text, problem):
    with pytest.raises(OutlookError, match=problem):
        UNMASeasonalOutlook(write(tmp_path, text))


def test_missing_outlook_file_is_rejected(tmp_path):
    with pytest.raises(OutlookError):
        UNMASeasonalOutlook(tmp_path / "missing.txt")


# --- SuitabilityAnalyser and AdvisoryGenerator -----------------------------

def test_analyser_rates_every_crop():
    rain = SeasonalRainfall(make_rainfall(TWO_SEASONS))
    results = SuitabilityAnalyser([Maize(), Beans(), Sorghum()], rain).rate_all(Season(3, 3))
    by_name = {r.crop.name: (r.expected_mm, r.rating) for r in results}
    # Maize and sorghum grow 4 months (Mar-Jun = 460 mm); beans 3 (Mar-May = 450 mm).
    assert by_name == {"Maize": (460.0, MARGINAL), "Beans": (450.0, SUITABLE),
                       "Sorghum": (460.0, SUITABLE)}


def test_analyser_needs_crops():
    with pytest.raises(AnalysisError):
        SuitabilityAnalyser([], SeasonalRainfall(make_rainfall(ONE_SEASON)))


def test_advisory_groups_crops_and_fits_one_sms():
    ratings = [CropRating(Maize(), 460, MARGINAL), CropRating(Beans(), 450, SUITABLE),
               CropRating(Sorghum(), 200, UNSUITABLE)]
    text = AdvisoryGenerator().generate("Masaka", Season(3, 3), ratings, "above normal")
    assert text.startswith("Masaka, Mar-May rains (above normal): Plant Beans at onset in Mar.")
    assert "Maize: risky" in text and "Avoid Sorghum." in text
    assert len(text) <= AdvisoryGenerator.MAX_LENGTH


def test_advisory_when_nothing_suits():
    ratings = [CropRating(Maize(), 100, UNSUITABLE)]
    text = AdvisoryGenerator().generate("Gulu", Season(4, 8), ratings)
    assert text == "Gulu, Apr-Nov rains: No crop is well suited this season. Avoid Maize."


def test_long_advisory_is_shortened_to_one_sms():
    ratings = [CropRating(Maize(), 460, MARGINAL), CropRating(Beans(), 450, SUITABLE),
               CropRating(Sorghum(), 200, UNSUITABLE)]
    text = AdvisoryGenerator().generate("A very long district name " * 3, Season(3, 3), ratings)
    assert len(text) <= AdvisoryGenerator.MAX_LENGTH


# --- The real data -----------------------------------------------------------

def load(name, lat, lon):
    return CSVSource(DATA_FILE).fetch_rainfall(Location(name, lat, lon))


def test_real_data_gulu_has_one_season_and_masaka_two():
    gulu = SeasonDetector(load("Gulu", 2.78, 32.30))
    masaka = SeasonDetector(load("Masaka", -0.33, 31.73))
    assert gulu.detect_regime() == "unimodal"
    assert masaka.detect_regime() == "bimodal"
    assert [s.label for s in masaka.seasons()] == ["Mar-May", "Sep-Dec"]


def test_real_outlook_file_is_valid():
    outlook = UNMASeasonalOutlook(OUTLOOK_FILE)
    for district in ["Gulu", "Lira", "Mbale", "Masaka"]:
        assert outlook.category_for(district) in UNMASeasonalOutlook.CATEGORIES
