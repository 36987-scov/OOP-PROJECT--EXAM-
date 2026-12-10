"""Domain models: the real-world things the system works with."""

from abc import ABC, abstractmethod

from src.exceptions import InvalidLocationError

# Approximate bounding box of Uganda, in decimal degrees.
UGANDA_LAT_RANGE = (-1.5, 4.3)
UGANDA_LON_RANGE = (29.5, 35.1)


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
    """Abstract base class for a crop."""

    def __init__(self, name: str, min_water_mm: float, max_water_mm: float,
                 growing_months: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def assess_suitability(self, season_rainfall_mm: float) -> str:
        """Return 'Suitable', 'Marginal' or 'Unsuitable' for a season's rainfall."""


class Maize(Crop):
    """Maize."""

    def __init__(self) -> None:
        raise NotImplementedError

    def assess_suitability(self, season_rainfall_mm: float) -> str:
        raise NotImplementedError
