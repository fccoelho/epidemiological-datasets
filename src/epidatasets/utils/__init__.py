"""Utility modules for epidatasets."""

from epidatasets.utils.cache import CacheManager
from epidatasets.utils.geo import standardize_country_code, to_geodataframe
from epidatasets.utils.io import merge_dataframes, save_to_multiple_formats
from epidatasets.utils.pdf import ExtractedTable, PDFMetadata, PDFParser
from epidatasets.utils.rate_limit import RateLimiter
from epidatasets.utils.validation import (
    DataValidator,
    ValidationReport,
    validate_year_range,
)

__all__ = [
    "CacheManager",
    "ExtractedTable",
    "PDFMetadata",
    "PDFParser",
    "RateLimiter",
    "DataValidator",
    "ValidationReport",
    "standardize_country_code",
    "to_geodataframe",
    "validate_year_range",
    "merge_dataframes",
    "save_to_multiple_formats",
]
