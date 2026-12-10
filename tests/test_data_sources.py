"""Tests for src/data_sources.py (CSVSource). Run with:  python -m pytest -v

Each test writes a tiny CSV into pytest's temporary folder (``tmp_path``),
so no real CHIRPS file is needed.
"""

import pytest

from src.data_sources import CSVSource
from src.exceptions import DataSourceError
from src.models import Location

HEADER = "district,year,month,rainfall_mm\n"
GULU = Location("Gulu", 2.78, 32.30)


def make_source(tmp_path, text):
    path = tmp_path / "rain.csv"
    path.write_text(text, encoding="utf-8")
    return CSVSource(path)


def test_returns_only_the_requested_district_as_numbers(tmp_path):
    source = make_source(tmp_path, HEADER + "Gulu,2015,1,10.5\nLira,2015,1,99\n")
    rows = source.fetch_rainfall(GULU)
    assert list(rows.columns) == ["year", "month", "rainfall_mm"]
    assert rows.to_dict("records") == [{"year": 2015, "month": 1, "rainfall_mm": 10.5}]


def test_district_names_with_spaces_and_case_still_match(tmp_path):
    source = make_source(tmp_path, HEADER + " gULU ,2015,1,10\n")
    assert len(source.fetch_rainfall(GULU)) == 1


def test_missing_file_raises_data_source_error(tmp_path):
    with pytest.raises(DataSourceError, match="not found"):
        CSVSource(tmp_path / "nope.csv").fetch_rainfall(GULU)


def test_empty_file_raises_data_source_error(tmp_path):
    with pytest.raises(DataSourceError, match="empty"):
        make_source(tmp_path, "").fetch_rainfall(GULU)


def test_missing_column_raises_data_source_error(tmp_path):
    with pytest.raises(DataSourceError, match="missing columns"):
        make_source(tmp_path, "district,year,month\nGulu,2015,1\n").fetch_rainfall(GULU)


def test_numeric_district_column_does_not_crash(tmp_path):
    with pytest.raises(DataSourceError, match="No rainfall data"):
        make_source(tmp_path, HEADER + "1,2015,1,10\n").fetch_rainfall(GULU)


@pytest.mark.parametrize("bad_row", [
    "Gulu,2015,1,abc",   # text rainfall
    "Gulu,2015,1,",      # blank rainfall
    "Gulu,2015,1,-5",    # negative rainfall
    "Gulu,2015,13,10",   # impossible month
])
def test_invalid_values_raise_data_source_error(tmp_path, bad_row):
    with pytest.raises(DataSourceError):
        make_source(tmp_path, HEADER + bad_row + "\n").fetch_rainfall(GULU)
