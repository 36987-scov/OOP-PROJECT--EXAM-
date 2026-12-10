"""Custom exceptions for AgroClimate Advisor.

Defining our own exception classes lets the rest of the system catch
*our* errors specifically (e.g. a bad location) without accidentally
hiding unrelated Python errors. Note that each one inherits from a
common base class -- this is inheritance used for error handling.
"""


class AgroClimateError(Exception):
    """Base class for every error raised by this system."""


class InvalidLocationError(AgroClimateError):
    """Raised when a location's name or coordinates are not valid."""


class DataSourceError(AgroClimateError):
    """Raised when rainfall data cannot be loaded or is malformed."""


class InvalidCropError(AgroClimateError):
    """Raised when a crop is defined with impossible values."""


class OutlookError(AgroClimateError):
    """Raised when the UNMA outlook file is missing or malformed."""


class AnalysisError(AgroClimateError):
    """Raised when the rainfall cannot be analysed (e.g. too little data)."""
