"""
ECDC Open Data Accessor (deprecated alias)

This module previously generated *synthetic placeholder* data. It is now a
thin backwards-compatible wrapper around the real
:class:`~epidatasets.sources.ecdc_atlas.ECDCAtlasAccessor`, which fetches
genuine surveillance data from the ECDC Surveillance Atlas REST API
(TESSy aggregates reported by EU/EEA Member States).

New code should use ``ecdc_atlas`` directly:

    >>> from epidatasets import get_source
    >>> atlas = get_source("ecdc_atlas")
    >>> atlas.get_disease_data("Dengue", years=[2024])

License: Open Data (EU Public License) — data attributed as
"Data provided by ECDC based on data reported by EU/EEA Member States."

Author: Flávio Codeço Coelho
License: MIT
"""

from __future__ import annotations

import logging
import warnings
from pathlib import Path
from typing import ClassVar

import pandas as pd

from epidatasets._base import BaseAccessor
from epidatasets.sources.ecdc_atlas import (
    ATTRIBUTION,
    ECDCAtlasAccessor,
    ECDCAtlasDataError,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

__all__ = [
    "ECDCOpenDataAccessor",
    "ECDCAtlasDataError",
    "get_ecdc_diseases",
    "get_ecdc_countries",
    "get_ecdc_disease_data",
]

_DEPRECATION_MSG = (
    "ECDCOpenDataAccessor is a deprecated alias for the real "
    "ECDCAtlasAccessor (ECDC Surveillance Atlas REST API). "
    "Use get_source('ecdc_atlas') instead."
)


class ECDCOpenDataAccessor(BaseAccessor):
    """
    Accessor for ECDC Open Data — European infectious disease surveillance.

    .. deprecated::
        Kept for backwards compatibility only; all queries are delegated
        to :class:`epidatasets.sources.ecdc_atlas.ECDCAtlasAccessor`
        (real ECDC Surveillance Atlas data, no synthetic values).

    Example:
        >>> ecdc = ECDCOpenDataAccessor()
        >>> ecdc.get_available_diseases()      # Atlas topic catalogue
        >>> ecdc.get_disease_data("Measles", years=[2022, 2023])
    """

    source_name: ClassVar[str] = "ecdc"
    source_description: ClassVar[str] = (
        "ECDC Open Data - European infectious disease surveillance "
        "(Surveillance Atlas REST API; deprecated alias for ecdc_atlas)"
    )
    source_url: ClassVar[str] = "https://atlas.ecdc.europa.eu/public/index.aspx"

    def __init__(self, cache_dir: str | Path | None = None):
        """
        Initialize the wrapper.

        Args:
            cache_dir: Passed through to the underlying
                :class:`ECDCAtlasAccessor` (default
                ``~/.cache/epidatasets/ecdc_atlas``).
        """
        self._atlas = ECDCAtlasAccessor(cache_dir=cache_dir)

    # ------------------------------------------------------------------
    # Catalogue (delegated to the Atlas)
    # ------------------------------------------------------------------

    def list_countries(self) -> pd.DataFrame:
        """Countries covered by ECDC surveillance (EU/EEA + neighbours)."""
        return self._atlas.list_countries()

    def get_available_countries(self) -> pd.DataFrame:
        """Alias for :meth:`list_countries`."""
        return self.list_countries()

    def get_available_diseases(self) -> pd.DataFrame:
        """Atlas health-topic catalogue (79 topics incl. all arboviruses)."""
        return self._atlas.get_available_diseases()

    def get_disease_categories(self) -> pd.DataFrame:
        """Disease categories and topic counts."""
        return self._atlas.get_disease_categories()

    # ------------------------------------------------------------------
    # Data queries (delegated, with deprecation warnings)
    # ------------------------------------------------------------------

    def get_disease_data(
        self,
        disease: str,
        country: str | None = None,
        countries: list[str] | None = None,
        years: range | list[int] | None = None,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """
        Get real annual surveillance data for a disease (deprecated).

        Args:
            disease: Disease name, alias or Atlas topic code (e.g.
                ``"Measles"``, ``"Dengue"``, ``"WNF"``).
            country: Single ISO 3166-1 alpha-2 code (e.g. ``"DE"``).
            countries: List of country codes (alternative to ``country``).
            years: Years to fetch (list or ``range``).
            use_cache: Use the on-disk response cache.

        Returns:
            Tidy DataFrame of reported cases; see
            :meth:`ECDCAtlasAccessor.get_disease_data`.
        """
        warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)
        selected = list(countries) if countries else None
        if country:
            selected = [country]
        year_list = list(years) if years is not None else None
        return self._atlas.get_disease_data(
            disease,
            countries=selected,
            years=year_list,
            admin_level="country",
            measure="cases",
            use_cache=use_cache,
        )

    def get_weekly_data(
        self,
        disease: str,
        country: str,
        year: int,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """
        Get weekly seasonal surveillance data (deprecated).

        .. note::
            Weekly datasets are only published for seasonal topics (e.g.
            West Nile in-season). For weekly West Nile data use
            :meth:`ECDCAtlasAccessor.get_wnf_season_report`.
        """
        warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)
        week_codes = [f"{year}-W{week:02d}" for week in range(1, 54)]
        try:
            return self._atlas.get_disease_data(
                disease,
                countries=[country],
                temporal="weekly",
                weeks=week_codes,
                measure="cases",
                use_cache=use_cache,
            )
        except ValueError as e:
            raise ECDCAtlasDataError(
                f"Weekly data unavailable for '{disease}' ({e})."
            ) from e


# Convenience functions -------------------------------------------------


def get_ecdc_diseases() -> pd.DataFrame:
    """Get the list of diseases available from the ECDC Atlas."""
    return ECDCOpenDataAccessor().get_available_diseases()


def get_ecdc_countries() -> pd.DataFrame:
    """Get the list of countries covered by ECDC surveillance."""
    return ECDCOpenDataAccessor().get_available_countries()


def get_ecdc_disease_data(
    disease: str,
    years: range | list[int] | None = None,
    country: str | None = None,
) -> pd.DataFrame:
    """
    Convenience function to get real disease data from the ECDC Atlas.

    Args:
        disease: Disease name, alias or Atlas topic code.
        years: Years to fetch.
        country: Optional ISO 3166-1 alpha-2 country code filter.
    """
    accessor = ECDCOpenDataAccessor()
    return accessor.get_disease_data(disease=disease, years=years, country=country)
