"""Data sources: where rainfall data comes from.

The rest of the system only talks to the abstract DataSource, so another
dataset can be added by writing one new subclass.
"""

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd

from src.exceptions import DataSourceError
from src.models import Location

REQUIRED_COLUMNS = {"district", "year", "month", "rainfall_mm"}


class DataSource(ABC):
    """Abstract interface for any source of monthly rainfall."""

    @abstractmethod
    def fetch_rainfall(self, location: Location) -> pd.DataFrame:
        """Return monthly rainfall for a location.

        Every subclass must return a DataFrame with the columns
        ``year``, ``month`` and ``rainfall_mm``.

        Raises:
            DataSourceError: if the data cannot be loaded.
        """


class CSVSource(DataSource):
    """Reads monthly rainfall from a CSV file prepared in QGIS from CHIRPS.

    Expected CSV columns: district, year, month, rainfall_mm
    (one row per district per month).
    """

    def __init__(self, csv_path: str | Path) -> None:
        self._csv_path = Path(csv_path)

    def fetch_rainfall(self, location: Location) -> pd.DataFrame:
        """Load the CSV and return only the rows for ``location``.

        The returned ``year`` and ``month`` columns are integers and
        ``rainfall_mm`` is a float, so the analysis code can do arithmetic
        on them safely.

        Raises:
            DataSourceError: if the file is missing, empty, unreadable, lacks
                a required column, has no rows for the district, or contains
                values that are not valid rainfall records.
        """
        try:
            data = pd.read_csv(self._csv_path)
        except FileNotFoundError as err:
            raise DataSourceError(f"Rainfall file not found: {self._csv_path}") from err
        except pd.errors.EmptyDataError as err:
            raise DataSourceError(f"Rainfall file is empty: {self._csv_path}") from err
        except (pd.errors.ParserError, UnicodeDecodeError, OSError) as err:
            raise DataSourceError(f"Could not read {self._csv_path}: {err}") from err

        missing = REQUIRED_COLUMNS - set(data.columns)
        if missing:
            raise DataSourceError(f"CSV is missing columns: {sorted(missing)}")

        # astype(str) copes with a numeric column; strip() copes with the
        # trailing spaces that QGIS exports sometimes leave in names.
        districts = data["district"].astype(str).str.strip().str.lower()
        rows = data[districts == location.name.lower()]
        if rows.empty:
            raise DataSourceError(f"No rainfall data for {location.name}.")

        return self._clean(rows[["year", "month", "rainfall_mm"]], location)

    @staticmethod
    def _clean(rows: pd.DataFrame, location: Location) -> pd.DataFrame:
        """Convert the columns to numbers and reject impossible values."""
        rows = rows.apply(pd.to_numeric, errors="coerce")

        if rows.isna().any().any():
            raise DataSourceError(
                f"Rainfall data for {location.name} has blank or non-numeric values."
            )
        if (rows["rainfall_mm"] < 0).any():
            raise DataSourceError(f"Rainfall data for {location.name} has negative values.")
        if not rows["month"].between(1, 12).all():
            raise DataSourceError(
                f"Rainfall data for {location.name} has months outside 1-12."
            )

        rows = rows.astype({"year": int, "month": int, "rainfall_mm": float})
        return rows.reset_index(drop=True)


class OpenMeteoSource(DataSource):
    """Live forecast from the Open-Meteo API (needs internet)."""

    def fetch_rainfall(self, location: Location) -> pd.DataFrame:
        raise NotImplementedError
