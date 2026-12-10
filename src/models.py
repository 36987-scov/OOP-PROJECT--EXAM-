"""Domain models: the real-world things the system works with."""

from abc import ABC, abstractmethod

from src.exceptions import AnalysisError, InvalidCropError, InvalidLocationError

# Approximate bounding box of Uganda, in decimal degrees.
UGANDA_LAT_RANGE = (-1.5, 4.3)
UGANDA_LON_RANGE = (29.5, 35.1)

# The three possible ratings. Using constants (not typed strings) means a
# typo becomes a NameError straight away instead of a silent wrong rating.
SUITABLE = "Suitable"
MARGINAL = "Marginal"
UNSUITABLE = "Unsuitable"


def _validated_coordinate(label: str, value: object,
                          valid_range: tuple[float, float]) -> float:
    """Convert ``value`` to a float and check it lies inside ``valid_range``.

    Any bad input (text such as "abc", None, NaN or an out-of-range number)
    raises InvalidLocationError, so callers only ever have to catch our own
    exception rather than Python's ValueError or TypeError.
    """
    try:
        number = float(value)
    except (TypeError, ValueError) as err:
        raise InvalidLocationError(f"{label} must be a number, got {value!r}.") from err

    low, high = valid_range
    # NaN fails every comparison, so it is rejected here too.
    if not low <= number <= high:
        raise InvalidLocationError(f"{label} {value} is outside Uganda ({low} to {high}).")
    return number


class Location:
    """A district location in Uganda.

    Encapsulation: the data is stored in "private" attributes (the leading
    underscore, e.g. ``self._latitude``). Other code reads it through
    properties, and any change goes through a setter that validates it.
    So a Location can never hold a latitude outside Uganda.

    Example:
        >>> gulu = Location("Gulu", 2.78, 32.30)
        >>> gulu.latitude
        2.78
    """

    def __init__(self, name: str, latitude: float, longitude: float) -> None:
        # Assigning through the properties (not self._name directly)
        # means the validation below runs even when the object is created.
        self.name = name
        self.latitude = latitude
        self.longitude = longitude

    @property
    def name(self) -> str:
        """The district name."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise InvalidLocationError("Location name must be a non-empty string.")
        self._name = value.strip()

    @property
    def latitude(self) -> float:
        """Latitude in decimal degrees; must lie within Uganda."""
        return self._latitude

    @latitude.setter
    def latitude(self, value: float) -> None:
        self._latitude = _validated_coordinate("Latitude", value, UGANDA_LAT_RANGE)

    @property
    def longitude(self) -> float:
        """Longitude in decimal degrees; must lie within Uganda."""
        return self._longitude

    @longitude.setter
    def longitude(self, value: float) -> None:
        self._longitude = _validated_coordinate("Longitude", value, UGANDA_LON_RANGE)

    def __repr__(self) -> str:
        return f"Location({self.name!r}, {self.latitude}, {self.longitude})"


class Crop(ABC):
    """Abstract base class for a crop.

    Abstraction: a Crop is never created directly (``Crop(...)`` raises
    TypeError) because "a crop" in general has no rule for judging rainfall.
    Each subclass (Maize, Beans, Sorghum) must supply its own
    ``assess_suitability``.

    Water needs are the total rainfall the crop needs over its whole growing
    period, from FAO Irrigation Water Management Training Manual No. 3
    (Brouwer & Heibloem, 1986).
    """

    def __init__(self, name: str, min_water_mm: float, max_water_mm: float,
                 growing_months: int) -> None:
        if not isinstance(name, str) or not name.strip():
            raise InvalidCropError("Crop name must be a non-empty string.")
        try:
            low, high = float(min_water_mm), float(max_water_mm)
        except (TypeError, ValueError) as err:
            raise InvalidCropError(f"{name}: water needs must be numbers.") from err
        # "not (0 < low < high)" also rejects NaN, which fails every comparison.
        if not 0 < low < high:
            raise InvalidCropError(
                f"{name}: need 0 < minimum < maximum water, got {low} and {high}."
            )
        # bool is a subclass of int in Python, so True would otherwise pass as 1.
        if isinstance(growing_months, bool) or not isinstance(growing_months, int) \
                or not 1 <= growing_months <= 12:
            raise InvalidCropError(f"{name}: growing months must be a whole number 1-12.")

        self._name = name.strip()
        self._min_water_mm = low
        self._max_water_mm = high
        self._growing_months = growing_months

    # Read-only properties: there are getters but no setters, so a crop's
    # water needs cannot be changed by accident after it is created.
    @property
    def name(self) -> str:
        return self._name

    @property
    def min_water_mm(self) -> float:
        return self._min_water_mm

    @property
    def max_water_mm(self) -> float:
        return self._max_water_mm

    @property
    def growing_months(self) -> int:
        return self._growing_months

    @abstractmethod
    def assess_suitability(self, season_rainfall_mm: float) -> str:
        """Return SUITABLE, MARGINAL or UNSUITABLE for a season's rainfall."""

    def _rate(self, season_rainfall_mm: float, dry_tolerance: float,
              wet_tolerance: float) -> str:
        """Shared rating rule the subclasses build on.

        Inside the water range -> Suitable. A little outside it (within the
        given tolerance, as a fraction of the limit) -> Marginal. Further
        outside -> Unsuitable.

        Example for maize (500-800 mm, dry tolerance 0.15):
        450 mm is below 500 but above 425 (= 500 x 0.85), so Marginal.
        """
        rain = self._checked_rainfall(season_rainfall_mm)
        if rain < self.min_water_mm * (1 - dry_tolerance):
            return UNSUITABLE
        if rain < self.min_water_mm:
            return MARGINAL
        if rain <= self.max_water_mm:
            return SUITABLE
        if rain <= self.max_water_mm * (1 + wet_tolerance):
            return MARGINAL
        return UNSUITABLE

    def _checked_rainfall(self, value: float) -> float:
        """Return ``value`` as a float, or raise AnalysisError if impossible."""
        try:
            rain = float(value)
        except (TypeError, ValueError) as err:
            raise AnalysisError(f"Rainfall must be a number, got {value!r}.") from err
        if not rain >= 0:  # also catches NaN
            raise AnalysisError(f"Rainfall cannot be negative, got {value!r}.")
        return rain

    def __repr__(self) -> str:
        return (f"{type(self).__name__}(needs {self.min_water_mm:.0f}-"
                f"{self.max_water_mm:.0f} mm over {self.growing_months} months)")


class Maize(Crop):
    """Maize: 500-800 mm over about 4 months (e.g. Longe 5 in Uganda).

    Uses the standard rule: copes with a small shortfall (15%) and a moderate
    excess (25%) before the rating drops to Unsuitable.
    """

    def __init__(self) -> None:
        super().__init__("Maize", 500, 800, growing_months=4)

    def assess_suitability(self, season_rainfall_mm: float) -> str:
        return self._rate(season_rainfall_mm, dry_tolerance=0.15, wet_tolerance=0.25)


class Beans(Crop):
    """Beans: 300-500 mm over about 3 months.

    Beans are sensitive to waterlogging and to rain at harvest (pods rot),
    so they tolerate only a 10% excess before becoming Unsuitable.
    """

    def __init__(self) -> None:
        super().__init__("Beans", 300, 500, growing_months=3)

    def assess_suitability(self, season_rainfall_mm: float) -> str:
        return self._rate(season_rainfall_mm, dry_tolerance=0.15, wet_tolerance=0.10)


class Sorghum(Crop):
    """Sorghum: 450-650 mm over about 4 months.

    Sorghum is drought tolerant, so it copes with up to 30% less rain than its
    minimum. It also copes with extra rain better than maize or beans, so
    excess rain only lowers it to Marginal, never to Unsuitable. This is the
    one crop whose rule is not just different numbers: it overrides the
    excess-rain behaviour completely.
    """

    EXCESS_STILL_SUITABLE = 1.25  # up to 25% above the maximum is still fine

    def __init__(self) -> None:
        super().__init__("Sorghum", 450, 650, growing_months=4)

    def assess_suitability(self, season_rainfall_mm: float) -> str:
        rain = self._checked_rainfall(season_rainfall_mm)
        if rain > self.max_water_mm:
            if rain <= self.max_water_mm * self.EXCESS_STILL_SUITABLE:
                return SUITABLE
            return MARGINAL
        return self._rate(rain, dry_tolerance=0.30, wet_tolerance=0.0)
