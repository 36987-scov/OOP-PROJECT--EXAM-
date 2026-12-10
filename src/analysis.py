"""Analysis layer: the rules and calculations.

How the advice is worked out, step by step:

1. SeasonDetector averages each calendar month over all years and marks a
   month "wet" if its average is at least 75 mm. Each run of wet months is a
   rainy Season. One season = unimodal, two = bimodal.
2. SeasonalRainfall adds up, for every past year, the rain a crop would get
   if planted at the start of a season (e.g. maize: 4 months from onset).
3. UNMASeasonalOutlook reads this season's forecast. "Above normal" means
   the season is expected to fall in the wettest third of past years, so the
   expected rainfall becomes the average of those wettest-third years.
4. SuitabilityAnalyser asks every crop to rate its expected rainfall.
5. AdvisoryGenerator turns the ratings into a short message (SMS length).
"""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.exceptions import AnalysisError, OutlookError
from src.models import MARGINAL, SUITABLE, UNSUITABLE, Crop

MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# A month counts as wet when its average rainfall is at least this much.
# Assumption: crops grow well when rainfall is at least about half of the
# evaporation demand (the FAO "length of growing period" idea); in Uganda
# that demand is roughly 4-5 mm a day, i.e. 120-150 mm a month.
WET_MONTH_MM = 75.0


def _check_month(month: object) -> int:
    """Return ``month`` if it is a whole number 1-12, else raise AnalysisError."""
    if isinstance(month, bool) or not isinstance(month, int) or not 1 <= month <= 12:
        raise AnalysisError(f"Month must be a whole number 1-12, got {month!r}.")
    return month


class Season:
    """A run of consecutive months, which may wrap past December.

    Example:
        >>> Season(11, 4).months
        [11, 12, 1, 2]
        >>> Season(11, 4).label
        'Nov-Feb'
    """

    def __init__(self, start_month: int, length: int) -> None:
        self._start_month = _check_month(start_month)
        if isinstance(length, bool) or not isinstance(length, int) \
                or not 1 <= length <= 12:
            raise AnalysisError(f"Season length must be 1-12 months, got {length!r}.")
        self._length = length

    @property
    def start_month(self) -> int:
        return self._start_month

    @property
    def length(self) -> int:
        return self._length

    @property
    def months(self) -> list[int]:
        """The months in order, e.g. [11, 12, 1] for November-January."""
        # (start - 1 + i) % 12 + 1 counts 1..12 and wraps December to January.
        return [(self.start_month - 1 + i) % 12 + 1 for i in range(self.length)]

    @property
    def label(self) -> str:
        if self.length == 12:
            return "all year"
        first, last = self.months[0], self.months[-1]
        return f"{MONTH_ABBR[first - 1]}-{MONTH_ABBR[last - 1]}"

    def __contains__(self, month: int) -> bool:
        return month in self.months

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Season):
            return NotImplemented
        return (self.start_month, self.length) == (other.start_month, other.length)

    def __hash__(self) -> int:
        return hash((self.start_month, self.length))

    def __repr__(self) -> str:
        return f"Season({self.label})"


def _validated_rainfall(rainfall: pd.DataFrame) -> pd.DataFrame:
    """Check the DataFrame has the columns every analysis class needs."""
    if not isinstance(rainfall, pd.DataFrame):
        raise AnalysisError("Rainfall must be a pandas DataFrame.")
    missing = {"year", "month", "rainfall_mm"} - set(rainfall.columns)
    if missing:
        raise AnalysisError(f"Rainfall data is missing columns: {sorted(missing)}")
    if rainfall.empty:
        raise AnalysisError("Rainfall data is empty.")
    return rainfall


class SeasonDetector:
    """Finds a location's rainy seasons from its monthly rainfall history."""

    def __init__(self, rainfall: pd.DataFrame, wet_month_mm: float = WET_MONTH_MM) -> None:
        rainfall = _validated_rainfall(rainfall)
        means = rainfall.groupby("month")["rainfall_mm"].mean()
        if sorted(means.index) != list(range(1, 13)):
            raise AnalysisError("Need rainfall for all 12 months to find the seasons.")
        self._monthly_means = means.sort_index()
        self._wet_month_mm = float(wet_month_mm)

    @property
    def monthly_means(self) -> pd.Series:
        """Average rainfall (mm) for months 1-12. A copy, so callers can't change ours."""
        return self._monthly_means.copy()

    def seasons(self) -> list[Season]:
        """Return the rainy seasons, ordered by the month they start."""
        wet = [self._monthly_means[m] >= self._wet_month_mm for m in range(1, 13)]
        if all(wet):
            return [Season(1, 12)]
        if not any(wet):
            return []

        seasons = []
        # Start the walk just after a dry month, so a season that runs across
        # December-January is found as one season, not split in two.
        first_dry = wet.index(False)
        run_start, run_length = None, 0
        for step in range(1, 13):
            index = (first_dry + step) % 12          # 0 = January
            if wet[index]:
                if run_start is None:
                    run_start = index + 1
                run_length += 1
            elif run_start is not None:
                seasons.append(Season(run_start, run_length))
                run_start, run_length = None, 0
        if run_start is not None:
            seasons.append(Season(run_start, run_length))
        return sorted(seasons, key=lambda s: s.start_month)

    def detect_regime(self) -> str:
        """'unimodal' (one rainy season), 'bimodal' (two), 'multimodal' or 'dry'."""
        count = len(self.seasons())
        return {0: "dry", 1: "unimodal", 2: "bimodal"}.get(count, "multimodal")

    def next_season(self, current_month: int) -> Season | None:
        """The first season starting in or after ``current_month`` (wrapping to next year)."""
        _check_month(current_month)
        seasons = self.seasons()
        if not seasons:
            return None
        upcoming = [s for s in seasons if s.start_month >= current_month]
        return upcoming[0] if upcoming else seasons[0]


class SeasonalRainfall:
    """Past rainfall totals for a planting window, and what to expect next.

    Example: for Masaka maize planted in September (4 months), ``totals(9, 4)``
    gives one Sep-Dec total per year since 1981.
    """

    TERCILES = ("below normal", "normal", "above normal")

    def __init__(self, rainfall: pd.DataFrame) -> None:
        self._rainfall = _validated_rainfall(rainfall)[["year", "month", "rainfall_mm"]].copy()

    def totals(self, start_month: int, n_months: int) -> pd.Series:
        """Rainfall over ``n_months`` from ``start_month``, one total per year.

        A window that crosses December (e.g. Nov-Feb) is counted under the
        year it starts in. Years with any month missing are left out, so a
        part-finished season never looks like a dry one.
        """
        window = Season(start_month, n_months)
        data = self._rainfall[self._rainfall["month"].isin(window.months)].copy()
        # Months before the start month belong to the season that began last year.
        data["season_year"] = data["year"].where(data["month"] >= start_month,
                                                 data["year"] - 1)
        grouped = data.groupby("season_year")["rainfall_mm"]
        complete = grouped.count() == n_months
        return grouped.sum()[complete]

    def expected(self, start_month: int, n_months: int,
                 outlook: str | None = None) -> float:
        """Expected rainfall (mm) for the window.

        With no outlook: the average of all years (the long-term average).
        With an outlook: the average of the matching third of past years,
        e.g. "above normal" -> the average of the wettest third.
        """
        totals = self.totals(start_month, n_months)
        if totals.empty:
            raise AnalysisError("No complete years of rainfall for this window.")
        if outlook is None:
            return float(totals.mean())

        outlook = outlook.strip().lower()
        if outlook not in self.TERCILES:
            raise AnalysisError(f"Unknown outlook {outlook!r}; use one of {self.TERCILES}.")
        if len(totals) < 3:
            raise AnalysisError("Need at least 3 years of rainfall to use an outlook.")
        ordered = totals.sort_values().to_list()
        third = len(ordered) // 3
        groups = {
            "below normal": ordered[:third],
            "normal": ordered[third:len(ordered) - third],
            "above normal": ordered[len(ordered) - third:],
        }
        chosen = groups[outlook]
        return sum(chosen) / len(chosen)


class UNMASeasonalOutlook:
    """The UNMA seasonal outlook, read from a small text file.

    File format (lines starting with # are comments)::

        season: Sep-Dec 2026
        Gulu: above normal
        Masaka: normal
    """

    CATEGORIES = SeasonalRainfall.TERCILES

    def __init__(self, outlook_path: str | Path) -> None:
        path = Path(outlook_path)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as err:
            raise OutlookError(f"Could not read the outlook file {path}: {err}") from err

        self._season_label = None
        self._months: list[int] = []
        self._by_district: dict[str, str] = {}
        for number, raw in enumerate(text.splitlines(), start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            key, sep, value = line.partition(":")
            if not sep:
                raise OutlookError(f"Line {number} needs 'name: value', got {raw!r}.")
            key, value = key.strip(), value.strip()
            if key.lower() == "season":
                self._season_label = value
                self._months = self._parse_months(value, number)
            else:
                category = value.lower()
                if category not in self.CATEGORIES:
                    raise OutlookError(
                        f"Line {number}: {value!r} is not one of {', '.join(self.CATEGORIES)}."
                    )
                self._by_district[key.lower()] = category

        if self._season_label is None:
            raise OutlookError("The outlook file has no 'season:' line.")
        if not self._by_district:
            raise OutlookError("The outlook file lists no districts.")

    @staticmethod
    def _parse_months(value: str, line_number: int) -> list[int]:
        """Turn 'Sep-Dec 2026' into [9, 10, 11, 12]."""
        first_word = value.split()[0] if value.split() else ""
        start, sep, end = first_word.partition("-")
        lookup = {name.lower(): i + 1 for i, name in enumerate(MONTH_ABBR)}
        if not sep or start.lower() not in lookup or end.lower() not in lookup:
            raise OutlookError(
                f"Line {line_number}: season must look like 'Sep-Dec 2026', got {value!r}."
            )
        first, last = lookup[start.lower()], lookup[end.lower()]
        return Season(first, (last - first) % 12 + 1).months

    @property
    def season_label(self) -> str:
        return self._season_label

    @property
    def months(self) -> list[int]:
        return list(self._months)

    def covers(self, season: Season) -> bool:
        """True if this outlook is for the season (its first month is covered)."""
        return season.start_month in self._months

    def category_for(self, district: str) -> str | None:
        """The outlook for a district, or None if the file does not list it."""
        return self._by_district.get(district.strip().lower())


@dataclass(frozen=True)
class CropRating:
    """One crop's result for one season. frozen=True makes it read-only."""

    crop: Crop
    expected_mm: float
    rating: str


class SuitabilityAnalyser:
    """Rates every crop for a season at one location."""

    def __init__(self, crops: list[Crop], seasonal_rainfall: SeasonalRainfall) -> None:
        if not crops or not all(isinstance(c, Crop) for c in crops):
            raise AnalysisError("SuitabilityAnalyser needs a non-empty list of Crop objects.")
        self._crops = list(crops)
        self._seasonal_rainfall = seasonal_rainfall

    def rate_all(self, season: Season, outlook: str | None = None) -> list[CropRating]:
        """Rate each crop if planted at the start of ``season``.

        Polymorphism: the loop calls ``crop.assess_suitability`` without
        knowing whether the crop is Maize, Beans or Sorghum; each one applies
        its own rule.
        """
        results = []
        for crop in self._crops:
            expected = self._seasonal_rainfall.expected(
                season.start_month, crop.growing_months, outlook
            )
            results.append(CropRating(crop, expected, crop.assess_suitability(expected)))
        return results


class AdvisoryGenerator:
    """Turns the ratings into a short advisory an officer can read out or SMS."""

    MAX_LENGTH = 160  # one SMS

    def generate(self, location_name: str, season: Season,
                 ratings: list[CropRating], outlook: str | None = None) -> str:
        """Return a plain-language advisory of at most 160 characters."""
        by_rating = {SUITABLE: [], MARGINAL: [], UNSUITABLE: []}
        for result in ratings:
            by_rating[result.rating].append(result.crop.name)

        heading = f"{location_name}, {season.label} rains"
        if outlook:
            heading += f" ({outlook})"
        onset = MONTH_ABBR[season.start_month - 1]

        if by_rating[SUITABLE]:
            plant = f"Plant {self._join(by_rating[SUITABLE])} at onset in {onset}."
        else:
            plant = "No crop is well suited this season."
        parts = [f"{heading}: {plant}"]
        if by_rating[MARGINAL]:
            parts.append(f"{self._join(by_rating[MARGINAL])}: risky, plant only with care.")
        if by_rating[UNSUITABLE]:
            parts.append(f"Avoid {self._join(by_rating[UNSUITABLE])}.")

        message = " ".join(parts)
        if len(message) > self.MAX_LENGTH and len(parts) > 2:
            # Too long for one SMS: keep the essentials (what to plant / avoid).
            message = " ".join([parts[0], parts[-1]])
        if len(message) > self.MAX_LENGTH:
            message = message[: self.MAX_LENGTH - 3].rstrip() + "..."
        return message

    @staticmethod
    def _join(names: list[str]) -> str:
        """['Maize', 'Beans', 'Sorghum'] -> 'Maize, Beans and Sorghum'."""
        if len(names) == 1:
            return names[0]
        return ", ".join(names[:-1]) + " and " + names[-1]
