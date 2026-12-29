"""
ECDC EpiPulse Data Accessor

EpiPulse is the European surveillance portal for infectious diseases
(https://epipulse.ecdc.europa.eu/) integrating indicator-based
surveillance (TESSy), event-based surveillance and molecular typing
across the 27 EU Member States + 3 EEA countries (and, for some
outputs, the whole WHO European Region).

**What is actually accessible programmatically?**

- Aggregate case counts by country/time are collected through the
  EpiPulse Cases platform and published openly through the **ECDC
  Surveillance Atlas** (``atlas.ecdc.europa.eu``), whose unauthenticated
  REST API is wrapped by :class:`ECDCAtlasAccessor`. This accessor
  delegates such aggregate queries to the Atlas — the numbers are the
  same TESSy/EpiPulse Case-based data.
- Line-level/microdata and event-based surveillance are **not**
  publicly downloadable: they require registration in the EpiPulse
  portal or a third-party data request to
  ``data.access@ecdc.europa.eu`` (see
  https://www.ecdc.europa.eu/en/publications-data/access-eueea-surveillance-data-third-parties).
  Requesting those raises :class:`EpiPulseAccessError` with guidance.

Arboviruses under EpiPulse surveillance: West Nile virus infection,
dengue, chikungunya virus disease, Zika virus infection, tick-borne
encephalitis, and others.

License: Open Data (EU Public License) — attribution required:
"Data provided by ECDC based on data reported by EU/EEA Member States."

Author: Flávio Codeço Coelho
License: MIT
"""

from __future__ import annotations

import logging
from typing import ClassVar

import pandas as pd

from epidatasets._base import BaseAccessor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

__all__ = [
    "EpiPulseAccessor",
    "EpiPulseAccessError",
    "get_epipulse_diseases",
    "get_epipulse_countries",
    "get_epipulse_cases",
]

TESSY_ACCESS_GUIDANCE = (
    "EpiPulse/TESSy line-level and event data are not publicly "
    "downloadable. Options: (1) aggregate case data via the ECDC "
    "Surveillance Atlas API — see epidatasets.sources.ecdc_atlas; "
    "(2) request EU/EEA surveillance data for research from ECDC at "
    "data.access@ecdc.europa.eu "
    "(https://www.ecdc.europa.eu/en/publications-data/"
    "access-eueea-surveillance-data-third-parties)."
)

#: Mapping from EpiPulse disease names to Atlas health-topic codes.
#: Aggregate case data for these diseases is served from the Atlas API.
_ATLAS_TOPIC_BY_DISEASE: dict[str, str] = {
    "West Nile": "WNF",
    "West Nile virus infection": "WNF",
    "Dengue": "DENGUE",
    "Chikungunya": "CHIK",
    "Zika": "ZIKA",
    "Tick-borne encephalitis": "TBE",
    "TBE": "TBE",
    "Malaria": "MALA",
    "Measles": "MEAS",
    "Mumps": "MUMP",
    "Rubella": "RUBE",
    "Pertussis": "PERT",
    "Diphtheria": "DIPH",
    "Tetanus": "TETA",
    "Polio": "POLI",
    "Hepatitis A": "HEPA",
    "Hepatitis B": "HEPB",
    "Hepatitis C": "HEPC",
    "Influenza": "INFL",
    "Legionnaires": "LEGI",
    "Legionnaires' disease": "LEGI",
    "Tuberculosis": "TUBE",
    "Q fever": "QFEV",
    "Brucellosis": "BRUC",
    "Leptospirosis": "LEPT",
    "Campylobacteriosis": "CAMP",
    "Salmonellosis": "SALM",
    "Shigellosis": "SHIG",
    "Listeriosis": "LIST",
    "VTEC": "STEC",
    "Chlamydia": "CHLAM",
    "Gonorrhoea": "GONO",
    "Syphilis": "SYPH",
    "HIV": "HIV",
    "Yersiniosis": "YERS",
    "Rabies": "RABI",
    "Tularaemia": "TULA",
    "Yellow fever": "YELF",
    "Crimean-Congo haemorrhagic fever": "CCHF",
    "Rift Valley fever": "RIFT",
}


class EpiPulseAccessError(Exception):
    """Raised for EpiPulse data that has no public download route."""


class EpiPulseAccessor(BaseAccessor):
    """
    Accessor for ECDC EpiPulse — European surveillance portal.

    Aggregate case counts are delegated to the ECDC Surveillance Atlas
    REST API (same TESSy/EpiPulse Case-based data). Fine-grained
    (line-list) and event-based data require ECDC registration or a
    data-access request — :meth:`get_events` raises with guidance.

    Example:
        >>> from epidatasets.sources.epipulse import EpiPulseAccessor
        >>> epipulse = EpiPulseAccessor()
        >>>
        >>> epipulse.get_available_diseases()   # incl. the arboviruses
        >>> epipulse.get_available_countries()  # EU/EEA (30) + neighbours
        >>>
        >>> # Aggregate dengue cases by country (via the Atlas API)
        >>> dengue = epipulse.get_cases("Dengue", year=2024)
        >>>
        >>> # Autochthonous West Nile cases in the EU/EEA
        >>> wnf = epipulse.get_cases(
        ...     "West Nile", year=2025,
        ...     population="Locally acquired cases",
        ... )

    Data Sources:
        - EpiPulse portal: https://epipulse.ecdc.europa.eu/
        - ECDC Surveillance Atlas (public aggregates):
          https://atlas.ecdc.europa.eu/public/index.aspx
        - Third-party TESSy access:
          https://www.ecdc.europa.eu/en/publications-data/access-eueea-surveillance-data-third-parties
    """

    source_name: ClassVar[str] = "epipulse"
    source_description: ClassVar[str] = (
        "ECDC EpiPulse - European surveillance portal (TESSy, EpiPulse "
        "Cases): aggregate case data via the ECDC Surveillance Atlas API; "
        "line-level and event data require an ECDC data-access request"
    )
    source_url: ClassVar[str] = "https://epipulse.ecdc.europa.eu/"

    # EU/EEA countries (ISO 3166-1 alpha-2)
    EU_COUNTRIES: ClassVar[dict[str, str]] = {
        "AT": "Austria",
        "BE": "Belgium",
        "BG": "Bulgaria",
        "HR": "Croatia",
        "CY": "Cyprus",
        "CZ": "Czechia",
        "DK": "Denmark",
        "EE": "Estonia",
        "FI": "Finland",
        "FR": "France",
        "DE": "Germany",
        "GR": "Greece",
        "HU": "Hungary",
        "IE": "Ireland",
        "IT": "Italy",
        "LV": "Latvia",
        "LT": "Lithuania",
        "LU": "Luxembourg",
        "MT": "Malta",
        "NL": "Netherlands",
        "PL": "Poland",
        "PT": "Portugal",
        "RO": "Romania",
        "SK": "Slovakia",
        "SI": "Slovenia",
        "ES": "Spain",
        "SE": "Sweden",
    }
    EEA_COUNTRIES: ClassVar[dict[str, str]] = {
        "IS": "Iceland",
        "LI": "Liechtenstein",
        "NO": "Norway",
    }

    #: Priority diseases under EpiPulse surveillance (metadata only).
    DISEASES: ClassVar[dict[str, dict]] = {
        # Vector-borne / arboviruses
        "West Nile": {"category": "vector_borne", "icd10": "A92.3"},
        "Dengue": {"category": "vector_borne", "icd10": "A90-A91"},
        "Chikungunya": {"category": "vector_borne", "icd10": "A92.0"},
        "Zika": {"category": "vector_borne", "icd10": "A92.8"},
        "Tick-borne encephalitis": {"category": "vector_borne", "icd10": "A84"},
        "Malaria": {"category": "vector_borne", "icd10": "B50-B54"},
        # Respiratory
        "Influenza": {"category": "respiratory", "icd10": "J09-J11"},
        "RSV": {"category": "respiratory", "icd10": "J12.1"},
        "Legionnaires": {"category": "respiratory", "icd10": "A48.1"},
        "Tuberculosis": {"category": "respiratory", "icd10": "A15-A19"},
        # Vaccine-preventable
        "Measles": {"category": "vaccine_preventable", "icd10": "B05"},
        "Mumps": {"category": "vaccine_preventable", "icd10": "B26"},
        "Rubella": {"category": "vaccine_preventable", "icd10": "B06"},
        "Pertussis": {"category": "vaccine_preventable", "icd10": "A37"},
        "Diphtheria": {"category": "vaccine_preventable", "icd10": "A36"},
        "Tetanus": {"category": "vaccine_preventable", "icd10": "A33-A35"},
        "Polio": {"category": "vaccine_preventable", "icd10": "A80"},
        # Food- and waterborne
        "Campylobacteriosis": {"category": "foodborne", "icd10": "A04.5"},
        "Salmonellosis": {"category": "foodborne", "icd10": "A02"},
        "Shigellosis": {"category": "foodborne", "icd10": "A03"},
        "VTEC": {"category": "foodborne", "icd10": "A04.3"},
        "Listeriosis": {"category": "foodborne", "icd10": "A32"},
        "Hepatitis A": {"category": "foodborne", "icd10": "B15"},
        # Blood-borne / STI
        "Chlamydia": {"category": "sti", "icd10": "A55-A56"},
        "Gonorrhoea": {"category": "sti", "icd10": "A54"},
        "Syphilis": {"category": "sti", "icd10": "A50-A53"},
        "HIV": {"category": "sti", "icd10": "B20-B24"},
        "Hepatitis B": {"category": "bloodborne", "icd10": "B16-B19"},
        "Hepatitis C": {"category": "bloodborne", "icd10": "B17.1-B18.2"},
        # Zoonoses / other
        "Q fever": {"category": "zoonotic", "icd10": "A78"},
        "Brucellosis": {"category": "zoonotic", "icd10": "A23"},
        "Leptospirosis": {"category": "zoonotic", "icd10": "A27"},
        "Yellow fever": {"category": "vector_borne", "icd10": "A95"},
        "Crimean-Congo haemorrhagic fever": {
            "category": "vector_borne",
            "icd10": "A98.0",
        },
        "Rift Valley fever": {"category": "vector_borne", "icd10": "A92.4"},
        "Mpox": {"category": "other", "icd10": "B04"},
        "Rabies": {"category": "zoonotic", "icd10": "A82"},
        "Tularaemia": {"category": "zoonotic", "icd10": "A21"},
        "Yersiniosis": {"category": "foodborne", "icd10": "A04.6"},
    }

    def __init__(self, cache_dir: str | None = None):
        """
        Initialize the accessor (no registration needed for aggregates).

        Args:
            cache_dir: Passed through to the underlying ECDC Atlas
                accessor's response cache (default
                ``~/.cache/epidatasets/ecdc_atlas``).
        """
        from epidatasets.sources.ecdc_atlas import ECDCAtlasAccessor

        self._atlas = ECDCAtlasAccessor(cache_dir=cache_dir)

    # ------------------------------------------------------------------
    # Catalogue
    # ------------------------------------------------------------------

    def get_available_diseases(self) -> pd.DataFrame:
        """
        Get the diseases under EpiPulse surveillance.

        Returns:
            DataFrame with ``disease``, ``category`` and ``icd10``.
        """
        rows = [
            {"disease": name, "category": info["category"], "icd10": info["icd10"]}
            for name, info in self.DISEASES.items()
        ]
        return pd.DataFrame(rows)

    def get_available_countries(self, region: str = "all") -> pd.DataFrame:
        """
        Get the countries covered by EpiPulse.

        Args:
            region: ``"EU"``, ``"EEA"`` or ``"all"`` (default).
        """
        rows = []
        if region in ("EU", "all"):
            rows += [
                {"code": code, "name": name, "region": "EU/EEA"}
                for code, name in self.EU_COUNTRIES.items()
            ]
        if region in ("EEA", "all"):
            rows += [
                {"code": code, "name": name, "region": "EU/EEA"}
                for code, name in self.EEA_COUNTRIES.items()
            ]
        return pd.DataFrame(rows)

    def list_countries(self) -> pd.DataFrame:
        """Alias for :meth:`get_available_countries`."""
        return self.get_available_countries()

    # ------------------------------------------------------------------
    # Aggregate case data (via the ECDC Surveillance Atlas API)
    # ------------------------------------------------------------------

    def get_cases(
        self,
        disease: str,
        country: str | None = None,
        region: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        year: int | None = None,
        years: list[int] | None = None,
        population: str | None = None,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """
        Get aggregate case counts for a disease (ECDC Atlas-backed).

        Only annual aggregates are published publicly; weekly seasonal
        data exists for West Nile (see
        :meth:`ECDCAtlasAccessor.get_wnf_season_report`). ``start_date``
        / ``end_date`` are interpreted as year filters when given.

        Args:
            disease: Disease name (e.g. ``"Dengue"``, ``"West Nile"``).
            country: ISO 3166-1 alpha-2 code or country name.
            region: Ignored (the Atlas covers EU/EEA + neighbours).
            start_date: ``"YYYY"`` or ``"YYYY-MM-DD"`` — start year.
            end_date: ``"YYYY"`` or ``"YYYY-MM-DD"`` — end year.
            year: Single year filter.
            years: Explicit list of years.
            population: Case population filter (e.g.
                ``"Locally acquired cases"``, ``"Travel-associated cases"``).
            use_cache: Use the response cache.

        Returns:
            Tidy DataFrame (see
            :meth:`ECDCAtlasAccessor.get_disease_data`).
        """
        topic_code = _ATLAS_TOPIC_BY_DISEASE.get(disease)
        if topic_code is None:
            raise EpiPulseAccessError(
                f"'{disease}' has no public aggregate source in the ECDC "
                "Surveillance Atlas. " + TESSY_ACCESS_GUIDANCE
            )
        year_list = years or ([year] if year else [])
        if not year_list and (start_date or end_date):

            def _year(x: str | None) -> int | None:
                return int(x[:4]) if x else None

            start_year = _year(start_date)
            end_year = _year(end_date)
            if start_year and end_year:
                year_list = list(range(start_year, end_year + 1))
            elif start_year is not None or end_year is not None:
                year_list = [start_year if start_year is not None else end_year]
        countries = [country] if country else None
        if region:
            logger.info(
                "region=%r ignored: Atlas aggregates cover EU/EEA and "
                "EU-neighbouring countries",
                region,
            )
        return self._atlas.get_disease_data(
            topic_code,
            countries=countries,
            years=year_list or None,
            population=population,
            admin_level="country",
            measure="cases",
            use_cache=use_cache,
        )

    # ------------------------------------------------------------------
    # Non-public data (honest errors, no fabrication)
    # ------------------------------------------------------------------

    def get_events(
        self,
        category: str | None = None,
        country: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        status: str | None = None,
    ) -> pd.DataFrame:
        """Not publicly available — raises :class:`EpiPulseAccessError`.

        Event-based surveillance signals live inside the restricted
        EpiPulse portal and the public CDTR reports
        (https://www.ecdc.europa.eu/en/publications-data/monitoring/weekly-threats-reports).
        """
        raise EpiPulseAccessError(
            "Event-based surveillance data is only available to registered "
            "EpiPulse users. " + TESSY_ACCESS_GUIDANCE
        )

    def get_line_list(self, disease: str) -> pd.DataFrame:
        """Not publicly available — raises :class:`EpiPulseAccessError`."""
        raise EpiPulseAccessError(
            f"Line-level data for '{disease}' (TESSy microdata) requires a "
            "third-party data request. " + TESSY_ACCESS_GUIDANCE
        )

    def get_surveillance_summary(
        self, country: str | None = None, year: int | None = None
    ) -> dict:
        """Static metadata about EpiPulse coverage (no fabricated stats)."""
        summary = {
            "source": "ECDC EpiPulse",
            "coverage": "EU/EEA (30 countries); WHO European Region for "
            "event-based surveillance",
            "aggregate_data_via": "ECDC Surveillance Atlas API "
            "(epidatasets 'ecdc_atlas' accessor)",
            "total_countries": len(self.EU_COUNTRIES) + len(self.EEA_COUNTRIES),
            "total_diseases": len(self.DISEASES),
        }
        if country:
            summary["country"] = country
        if year:
            summary["year"] = year
        return summary


# Convenience functions -------------------------------------------------


def get_epipulse_diseases() -> pd.DataFrame:
    """Get the list of diseases under EpiPulse surveillance."""
    return EpiPulseAccessor().get_available_diseases()


def get_epipulse_countries(region: str = "all") -> pd.DataFrame:
    """Get the countries covered by EpiPulse."""
    return EpiPulseAccessor().get_available_countries(region=region)


def get_epipulse_cases(
    disease: str,
    country: str | None = None,
    year: int | None = None,
    years: list[int] | None = None,
) -> pd.DataFrame:
    """
    Convenience function: aggregate case counts via the Atlas API.

    >>> get_epipulse_cases("Dengue", year=2024)
    """
    return EpiPulseAccessor().get_cases(
        disease=disease, country=country, year=year, years=years
    )
