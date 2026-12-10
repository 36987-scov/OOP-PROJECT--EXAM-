"""Analysis layer: the rules and calculations."""

import pandas as pd

from src.models import Crop


class SeasonDetector:
    """Decides whether a location's rainfall is unimodal or bimodal."""

    def __init__(self, rainfall: pd.DataFrame) -> None:
        raise NotImplementedError

    def detect_regime(self) -> str:
        """Return 'unimodal' or 'bimodal'."""
        raise NotImplementedError


class UNMASeasonalOutlook:
    """The UNMA outlook for the coming season: 'above normal', 'normal'
    or 'below normal', read from a small text file."""

    def __init__(self, outlook_path: str) -> None:
        raise NotImplementedError

    def adjust(self, expected_rainfall_mm: float) -> float:
        """Return expected rainfall adjusted by the outlook."""
        raise NotImplementedError


class SuitabilityAnalyser:
    """Rates every crop for a location."""

    def __init__(self, crops: list[Crop]) -> None:
        raise NotImplementedError

    def rate_all(self, season_rainfall_mm: float) -> dict[str, str]:
        """Return {crop name: rating} for every crop."""
        raise NotImplementedError


class AdvisoryGenerator:
    """Turns the results into a short advisory an officer can read out."""

    def generate(self, location_name: str, regime: str,
                 ratings: dict[str, str], outlook: str) -> str:
        """Return a plain-language advisory of about 160 characters."""
        raise NotImplementedError
