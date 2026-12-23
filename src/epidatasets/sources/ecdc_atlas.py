"""
ECDC Surveillance Atlas of Infectious Diseases Accessor

Provides access to **real** epidemiological data from the ECDC
Surveillance Atlas of Infectious Diseases via its unauthenticated
``AtlasService`` REST API — the same JSON backend that powers the
interactive Atlas GUI (https://atlas.ecdc.europa.eu/public/index.aspx)
and ECDC's own ``EpiSignalDetection`` R package.

The Atlas aggregates data reported by EU/EEA Member States to
TESSy (The European Surveillance System).  All arboviruses under
EU surveillance are covered, including:

- West Nile virus infection (``WNF``, annual + seasonal weekly datasets)
- Dengue (``DENGUE``) — with locally-acquired vs travel-associated splits
- Chikungunya virus disease (``CHIK``)
- Zika virus infection (``ZIKA``)
- Tick-borne encephalitis (``TBE``), Crimean-Congo haemorrhagic fever
  (``CCHF``), Rift Valley fever (``RIFT``), Yellow fever (``YELF``),
  Malaria (``MALA``) and more.

Discovery flow (all unauthenticated JSON):

1. ``GetHealthTopics``
2. ``GetDatasetsForHealthTopic?healthTopicId={id}``
3. ``GetIndicatorMeasuresForHealthTopicAndDataset?healthTopicId={id}&datasetId={id}``
4. ``GetMeasuresResults?...``  ->  actual case counts / rates

Additional data sources wrapped by this accessor:

- **West Nile virus monthly reports** (wnv-monthly.ecdc.europa.eu):
  NUTS3/GAUL1-level locally-acquired human case tables embedded in the
  archived season reports (machine-readable HTML), 2024 onwards.
  Historical season summaries since 2011 live on the ECDC website.
- **Travel-associated dengue cases** CSVs (by place of infection),
  current year + five-year aggregates.

Note: TESSy line-level/microdata access requires a request to
data.access@ecdc.europa.eu and is out of scope here.

License: EU public open data — attribute as
"Data provided by ECDC based on data reported by EU/EEA Member States."

Author: Flávio Codeço Coelho
License: MIT
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, ClassVar

import pandas as pd
import requests

from epidatasets._base import BaseAccessor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

__all__ = ["ECDCAtlasAccessor", "ECDCAtlasDataError"]

#: Required attribution for any publication of ECDC surveillance data.
ATTRIBUTION = "Data provided by ECDC based on data reported by EU/EEA Member States."

#: Static catalogue of Atlas health topics, verified against the live
#: ``GetHealthTopics`` endpoint (2026-12).  Used as an offline fallback
#: and refreshed from the API whenever a session is available.
FALLBACK_HEALTH_TOPICS: list[tuple[str, int, str, str]] = [
    # (code, id, label, category)
    ("AH1N1", 1, "Pandemic influenza, A(H1N1)", "respiratory"),
    ("AIDS", 2, "Acquired immunodeficiency syndrome", "sti"),
    ("AMC", 3, "Antimicrobial consumption", "amr_hai"),
    ("AMR", 4, "Antimicrobial resistance", "amr_hai"),
    ("ANTH", 5, "Anthrax", "zoonotic"),
    ("ARENA", 6, "Arenavirus infection", "zoonotic"),
    ("BOTU", 7, "Botulism", "food_waterborne"),
    ("BRUC", 8, "Brucellosis", "zoonotic"),
    ("CAMP", 9, "Campylobacteriosis", "food_waterborne"),
    ("CAMPISO", 67, "Campylobacter isolate", "food_waterborne"),
    ("CCHF", 10, "Crimean-Congo haemorrhagic fever", "vector_borne"),
    ("CHIK", 11, "Chikungunya virus disease", "vector_borne"),
    ("CHLAM", 12, "Chlamydia infection", "sti"),
    ("CHOL", 13, "Cholera", "food_waterborne"),
    ("CONSYPH", 14, "Syphilis, congenital", "sti"),
    ("CRYP", 15, "Cryptosporidiosis", "food_waterborne"),
    ("DENGUE", 16, "Dengue", "vector_borne"),
    ("DETERMINANT", 73, "Determinants", "other"),
    ("DIPH", 17, "Diphtheria", "vaccine_preventable"),
    ("ECHI", 18, "Echinococcosis", "zoonotic"),
    ("ECOLIISO", 65, "E. coli isolate", "food_waterborne"),
    ("FILO", 19, "Ebola and Marburg virus disease", "zoonotic"),
    ("GIAR", 20, "Giardiasis", "food_waterborne"),
    ("GONO", 21, "Gonorrhoea", "sti"),
    ("GONOAMR", 68, "Gonococcal Antimicrobial Resistance Surveillance", "amr_hai"),
    ("HAEINF", 22, "Invasive Haemophilus influenzae disease", "invasive_bacterial"),
    ("HAI", 23, "Healthcare-associated infections", "amr_hai"),
    (
        "HAIICU",
        79,
        "Healthcare-associated infections in intensive care units",
        "amr_hai",
    ),
    (
        "HAICDI",
        78,
        "Healthcare-associated infections: Clostridium difficile infections",
        "amr_hai",
    ),
    (
        "HAISSI",
        77,
        "Healthcare-associated infections: surgical site infections",
        "amr_hai",
    ),
    ("HANTA", 24, "Hantavirus infection", "zoonotic"),
    ("HEPA", 25, "Hepatitis A", "food_waterborne"),
    ("HEPB", 26, "Hepatitis B", "bloodborne"),
    ("HEPC", 27, "Hepatitis C", "bloodborne"),
    ("HIV", 28, "HIV infection", "sti"),
    ("HIVAIDS", 75, "HIV infection and AIDS", "sti"),
    ("INFL", 29, "Influenza", "respiratory"),
    ("LEGI", 30, "Legionnaires' disease", "respiratory"),
    ("LEPT", 31, "Leptospirosis", "zoonotic"),
    ("LIST", 33, "Listeriosis", "food_waterborne"),
    ("LISTISO", 64, "Listeria isolate", "food_waterborne"),
    ("LGV", 32, "Chlamydia infection, lymphogranuloma venereum", "sti"),
    ("LSTEMP", 71, "Land surface temperature", "environmental"),
    ("LYMENEURO", 76, "Lyme Neuroborreliosis", "vector_borne"),
    ("MALA", 34, "Malaria", "vector_borne"),
    ("MEAS", 35, "Measles", "vaccine_preventable"),
    ("MENI", 36, "Invasive meningococcal disease", "invasive_bacterial"),
    ("MUMP", 37, "Mumps", "vaccine_preventable"),
    ("MYCOISO", 66, "Mycobacterium isolate", "other"),
    ("PNEU", 40, "Invasive pneumococcal disease", "invasive_bacterial"),
    ("PERT", 38, "Pertussis", "vaccine_preventable"),
    ("PLAG", 39, "Plague", "zoonotic"),
    ("POLI", 41, "Poliomyelitis", "vaccine_preventable"),
    ("QFEV", 42, "Q fever", "zoonotic"),
    ("RABI", 43, "Rabies", "zoonotic"),
    ("RIFT", 44, "Rift valley fever", "vector_borne"),
    ("RSV", 74, "Respiratory Syncytial Virus", "respiratory"),
    ("RUBE", 45, "Rubella", "vaccine_preventable"),
    ("SALM", 46, "Salmonellosis", "food_waterborne"),
    ("SALMISO", 63, "Salmonella isolate", "food_waterborne"),
    ("SARS", 47, "Severe acute respiratory syndrome", "respiratory"),
    ("SHIG", 48, "Shigellosis", "food_waterborne"),
    ("SPOX", 49, "Smallpox", "other"),
    ("STEC", 59, "STEC/VTEC infection", "food_waterborne"),
    ("SYPH", 50, "Syphilis", "sti"),
    ("TBE", 56, "Tick-borne encephalitis", "vector_borne"),
    ("TETA", 51, "Tetanus", "vaccine_preventable"),
    ("TOXO", 52, "Toxoplasmosis, congenital", "zoonotic"),
    ("TRIC", 53, "Trichinellosis", "zoonotic"),
    ("TUBE", 54, "Tuberculosis", "respiratory"),
    ("TULA", 55, "Tularaemia", "zoonotic"),
    ("TYPH", 69, "Typhoid/Paratyphoid Fever", "food_waterborne"),
    ("VECTOR", 72, "Vectors", "environmental"),
    ("VCJD", 57, "Creutzfeldt-Jakob disease, variant", "other"),
    ("WNF", 60, "West Nile virus infection", "vector_borne"),
    ("YELF", 61, "Yellow fever", "vector_borne"),
    ("YERS", 62, "Yersiniosis", "food_waterborne"),
    ("ZIKA", 70, "Zika virus infection", "vector_borne"),
]

#: Health-topic codes of the arboviruses under EU surveillance.
ARBOVIRUS_CODES: list[str] = [
    "WNF",
    "DENGUE",
    "CHIK",
    "ZIKA",
    "TBE",
    "CCHF",
    "RIFT",
    "YELF",
    "MALA",
]

#: Friendly aliases accepted by ``get_disease_data``.
DISEASE_ALIASES: dict[str, str] = {
    "west nile": "WNF",
    "west nile virus": "WNF",
    "west nile fever": "WNF",
    "wnv": "WNF",
    "dengue": "DENGUE",
    "dengue fever": "DENGUE",
    "chikungunya": "CHIK",
    "zika": "ZIKA",
    "zika virus": "ZIKA",
    "tick-borne encephalitis": "TBE",
    "tbe": "TBE",
    "crimean-congo haemorrhagic fever": "CCHF",
    "cchf": "CCHF",
    "rift valley fever": "RIFT",
    "yellow fever": "YELF",
    "malaria": "MALA",
    "measles": "MEAS",
    "mumps": "MUMP",
    "rubella": "RUBE",
    "pertussis": "PERT",
    "diphtheria": "DIPH",
    "tetanus": "TETA",
    "polio": "POLI",
    "hepatitis a": "HEPA",
    "hepatitis b": "HEPB",
    "hepatitis c": "HEPC",
    "hiv": "HIV",
    "aids": "AIDS",
    "influenza": "INFL",
    "tuberculosis": "TUBE",
    "legionnaires' disease": "LEGI",
    "legionellosis": "LEGI",
    "campylobacteriosis": "CAMP",
    "salmonellosis": "SALM",
    "shigellosis": "SHIG",
    "listeriosis": "LIST",
    "q fever": "QFEV",
    "brucellosis": "BRUC",
    "leptospirosis": "LEPT",
    "rabies": "RABI",
    "tularaemia": "TULA",
    "yersiniosis": "YERS",
    "cholera": "CHOL",
    "typhoid": "TYPH",
    "gonorrhoea": "GONO",
    "syphilis": "SYPH",
    "chlamydia": "CHLAM",
    "trichinellosis": "TRIC",
    "echinococcosis": "ECHI",
    "anthrax": "ANTH",
    "botulism": "BOTU",
    "hantavirus": "HANTA",
    "plague": "PLAG",
    "lyme neuroborreliosis": "LYMENEURO",
}

#: ``measure`` aliases -> (label match, fallback substring match)
MEASURE_ALIASES: dict[str, str] = {
    "cases": "Reported cases",
    "notification_rate": "Notification rate",
    "age_standardised_rate": "Age standardised rate",
    "population": "Human population",
    "confirmed_cumulative": "Confirmed human cases current season",
}

#: EU/EEA member states plus EU-neighbouring countries reporting to ECDC.
COUNTRIES: dict[str, str] = {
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
    "IS": "Iceland",
    "IE": "Ireland",
    "IT": "Italy",
    "LV": "Latvia",
    "LI": "Liechtenstein",
    "LT": "Lithuania",
    "LU": "Luxembourg",
    "MT": "Malta",
    "NL": "Netherlands",
    "NO": "Norway",
    "PL": "Poland",
    "PT": "Portugal",
    "RO": "Romania",
    "SK": "Slovakia",
    "SI": "Slovenia",
    "ES": "Spain",
    "SE": "Sweden",
}
EU_NEIGHBOURING_COUNTRIES: dict[str, str] = {
    "AL": "Albania",
    "BA": "Bosnia and Herzegovina",
    "XK": "Kosovo*",
    "ME": "Montenegro",
    "MK": "North Macedonia",
    "RS": "Serbia",
    "TR": "Türkiye",
}

#: ResolutionList TimeUnitCode -> GetMeasuresResults ``timeUnit`` value.
_TIME_UNIT_PARAM = {"Y": "Year", "M": "Month", "W": "Week", "D": "Day"}


class ECDCAtlasDataError(Exception):
    """Raised when the ECDC Atlas API is unreachable or returns bad data."""


class ECDCAtlasAccessor(BaseAccessor):
    """
    Accessor for the ECDC Surveillance Atlas of Infectious Diseases
    (unauthenticated ``AtlasService`` REST API) plus the ECDC West Nile
    virus monthly reports and travel-associated dengue datasets.

    Example:
        >>> from epidatasets.sources.ecdc_atlas import ECDCAtlasAccessor
        >>> atlas = ECDCAtlasAccessor()
        >>>
        >>> # Explore the catalogue (live discovery, cached)
        >>> atlas.list_health_topics()          # 79 topics
        >>> atlas.list_arboviruses()            # WNF, DENGUE, CHIK, ZIKA, ...
        >>> atlas.list_datasets("WNF")          # CURRENT.*, yearly snapshots
        >>>
        >>> # Annual reported cases for all EU/EEA countries
        >>> dengue = atlas.get_disease_data("Dengue", years=[2023, 2024])
        >>>
        >>> # Autochthonous (locally acquired) cases only
        >>> local = atlas.get_disease_data(
        ...     "Dengue", years=[2024],
        ...     population="Locally acquired cases",
        ... )
        >>>
        >>> # NUTS3-level annual data (where published)
        >>> nuts = atlas.get_disease_data("WNF", admin_level="nuts3", years=[2025])
        >>>
        >>> # West Nile seasonal NUTS3 tables from the ECDC monthly reports
        >>> season = atlas.get_wnf_season_report(2025)
        >>> atlas.list_wnf_season_reports()
        >>>
        >>> # Travel-associated dengue by place of infection
        >>> travel = atlas.get_dengue_travel_cases()

    Data Sources:
        - Atlas REST API:
          https://atlas.ecdc.europa.eu/public/AtlasService/rest/GetHealthTopics
        - Atlas GUI: https://atlas.ecdc.europa.eu/public/index.aspx
        - WNV monthly reports: https://wnv-monthly.ecdc.europa.eu/
        - Dengue traveller surveillance:
          https://www.ecdc.europa.eu/en/dengue/surveillance/dengue-virus-infections-travellers
        - TESSy third-party access (line-level data):
          https://www.ecdc.europa.eu/en/publications-data/access-eueea-surveillance-data-third-parties
    """

    source_name: ClassVar[str] = "ecdc_atlas"
    source_description: ClassVar[str] = (
        "ECDC Surveillance Atlas of Infectious Diseases: real-time access to "
        "TESSy-based surveillance for 79 health topics across EU/EEA "
        "countries (annual, and weekly seasonal datasets), including the "
        "arboviruses West Nile, dengue, chikungunya, Zika, TBE, CCHF, Rift "
        "Valley and yellow fever; plus West Nile NUTS3 season reports and "
        "travel-associated dengue datasets"
    )
    source_url: ClassVar[str] = "https://atlas.ecdc.europa.eu/public/index.aspx"

    REST_BASE = "https://atlas.ecdc.europa.eu/public/AtlasService/rest"
    WNV_MONTHLY_ARCHIVE = "https://wnv-monthly.ecdc.europa.eu/archive"
    DENGUE_TRAVEL_BASE = "https://www.ecdc.europa.eu/sites/default/files/documents"
    #: Datasets for the current transmission season, WNF weekly.
    CURRENT_DATASET_PREFIX = "CURRENT."
    #: Bumped when the cached payload schema changes; invalidates old caches.
    CACHE_VERSION: ClassVar[str] = "v2"

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        cache_ttl_days: float = 1.0,
        discovery_ttl_days: float = 7.0,
        timeout: int = 60,
    ):
        """
        Initialize the accessor.

        Args:
            cache_dir: Directory for cached API responses
                (default ``~/.cache/epidatasets/ecdc_atlas``).
            cache_ttl_days: TTL (days) for cached ``GetMeasuresResults``
                responses. The Atlas refreshes annual data periodically and
                weekly data once per week during transmission seasons.
            discovery_ttl_days: TTL (days) for cached catalogue metadata
                (health topics, datasets, measures).
            timeout: HTTP timeout in seconds.
        """
        if cache_dir is None:
            cache_dir = os.path.join(
                os.path.expanduser("~"), ".cache", "epidatasets", "ecdc_atlas"
            )
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache_ttl_days = cache_ttl_days
        self._discovery_ttl_days = discovery_ttl_days
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) epidatasets/"
                    "ECDCAtlasAccessor (Research Purpose)"
                ),
                "Accept": "application/json,text/html,*/*",
            }
        )
        # In-memory metadata caches (per instance)
        self._topics_df: pd.DataFrame | None = None
        self._datasets_cache: dict[int, pd.DataFrame] = {}
        self._measures_cache: dict[tuple[int, int], pd.DataFrame] = {}

    # ------------------------------------------------------------------
    # Low-level helpers
    # ------------------------------------------------------------------

    def _get_json(self, path: str, params: dict | None = None) -> dict:
        url = f"{self.REST_BASE}/{path}"
        try:
            resp = self._session.get(url, params=params, timeout=self.timeout)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            raise ECDCAtlasDataError(
                f"ECDC Atlas request failed ({url}): {e}. "
                "The Atlas may be temporarily unavailable — try again later."
            ) from e
        except ValueError as e:
            raise ECDCAtlasDataError(
                f"ECDC Atlas returned invalid JSON for {url}: {e}"
            ) from e

    def _disk_cache(
        self,
        key: str,
        ttl_days: float,
        producer: Callable[[], object],
        use_cache: bool = True,
    ) -> object:
        """Load JSON from a disk cache or produce, store and return it."""
        safe = hashlib.sha1(f"{self.CACHE_VERSION}:{key}".encode("utf-8")).hexdigest()[
            :24
        ]
        path = self.cache_dir / f"{safe}.json"
        if use_cache and path.exists():
            age = time.time() - path.stat().st_mtime
            if age < ttl_days * 86400:
                try:
                    return json.loads(path.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    logger.warning("Ignoring corrupt cache file %s", path)
        data = producer()
        try:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            tmp.replace(path)
        except OSError as e:  # cache is best-effort
            logger.warning("Could not write cache file %s: %s", path, e)
        return data

    # ------------------------------------------------------------------
    # Catalogue discovery
    # ------------------------------------------------------------------

    @staticmethod
    def _fallback_topics() -> list[dict]:
        return [
            {
                "disease_code": code,
                "health_topic_id": tid,
                "disease": label,
                "category": cat,
            }
            for code, tid, label, cat in FALLBACK_HEALTH_TOPICS
        ]

    def list_health_topics(self, use_cache: bool = True) -> pd.DataFrame:
        """
        Return the Atlas health-topic catalogue (code, id, label, category).

        Categories are assigned heuristically for offline metadata; the
        authoritative identifiers are ``disease_code`` and
        ``health_topic_id``, fetched live from ``GetHealthTopics`` when
        possible.
        """
        if self._topics_df is not None:
            return self._topics_df.copy()
        categories = {code: cat for code, _, _, cat in FALLBACK_HEALTH_TOPICS}
        static = {code: (tid, label) for code, tid, label, _ in FALLBACK_HEALTH_TOPICS}

        def _produce() -> list[dict]:
            payload = self._get_json("GetHealthTopics")
            rows = []
            for t in payload.get("HealthTopics", []):
                code, tid, label = t.get("Code"), t.get("Id"), t.get("Label")
                rows.append(
                    {
                        "disease_code": code,
                        "health_topic_id": tid,
                        "disease": label,
                        "category": categories.get(code, "other"),
                    }
                )
            if not rows:
                raise ECDCAtlasDataError("GetHealthTopics returned no topics")
            return rows

        try:
            rows = self._disk_cache(
                "GetHealthTopics",
                self._discovery_ttl_days,
                _produce,
                use_cache,
            )
        except ECDCAtlasDataError as e:
            logger.warning("Using static health-topic catalogue: %s", e)
            rows = self._fallback_topics()
        missing = {c for c in categories} - {r["disease_code"] for r in rows}
        if missing:
            # merge any topics missing from the live listing (e.g. retired)
            for code in sorted(missing):
                tid, label = static[code]
                rows.append(
                    {
                        "disease_code": code,
                        "health_topic_id": tid,
                        "disease": label,
                        "category": categories[code],
                    }
                )
        df = pd.DataFrame(rows).sort_values("disease_code").reset_index(drop=True)
        self._topics_df = df
        return df.copy()

    def list_arboviruses(self) -> pd.DataFrame:
        """Return the arbovirus topics under EU surveillance."""
        topics = self.list_health_topics()
        return topics[topics["disease_code"].isin(ARBOVIRUS_CODES)].reset_index(
            drop=True
        )

    def get_available_diseases(self) -> pd.DataFrame:
        """Alias for :meth:`list_health_topics` (all 79 Atlas topics)."""
        return self.list_health_topics()

    def get_available_countries(self) -> pd.DataFrame:
        """Return EU/EEA and EU-neighbouring countries with codes."""
        rows = [
            {"country_code": c, "country_name": n, "group": "EU/EEA"}
            for c, n in COUNTRIES.items()
        ] + [
            {"country_code": c, "country_name": n, "group": "EU neighbouring"}
            for c, n in EU_NEIGHBOURING_COUNTRIES.items()
        ]
        return pd.DataFrame(rows)

    def list_countries(self) -> pd.DataFrame:
        """Return countries covered by ECDC surveillance."""
        return self.get_available_countries()

    def get_disease_categories(self) -> pd.DataFrame:
        """Return disease categories and topic counts."""
        topics = self.list_health_topics()
        return (
            topics.groupby("category", as_index=False)
            .size()
            .rename(columns={"size": "disease_count"})
            .sort_values("category")
            .reset_index(drop=True)
        )

    def _resolve_topic(self, disease: str) -> dict:
        topics = self.list_health_topics()
        query = disease.strip()
        if query in topics["disease_code"].values:
            row = topics[topics["disease_code"] == query].iloc[0]
            return row.to_dict()
        labels = topics["disease"].str.casefold()
        match = labels == query.casefold()
        if match.any():
            return topics[match].iloc[0].to_dict()
        alias = DISEASE_ALIASES.get(query.casefold())
        if alias and (topics["disease_code"] == alias).any():
            return topics[topics["disease_code"] == alias].iloc[0].to_dict()
        raise ValueError(
            f"Unknown disease '{disease}'. Pass an Atlas topic code (e.g. "
            "'WNF', 'DENGUE'), a label (e.g. 'West Nile virus infection') "
            "or a supported alias. See list_health_topics()."
        )

    def list_datasets(self, disease: str, use_cache: bool = True) -> pd.DataFrame:
        """
        Return the datasets published for a health topic.

        Typical codes: ``CURRENT.GENERAL`` (annual data for all topics),
        ``CURRENT.<TOPIC>.WEEKLY`` (current seasonal weekly data) and
        per-year snapshots such as ``2025.EVD.YEARLY.PUBLIC.V1``.
        """
        topic = self._resolve_topic(disease)
        tid = int(topic["health_topic_id"])
        if tid in self._datasets_cache:
            return self._datasets_cache[tid].copy()

        def _produce() -> list[dict]:
            payload = self._get_json(
                "GetDatasetsForHealthTopic", {"healthTopicId": tid}
            )
            rows = [
                {
                    "dataset_code": d.get("Code"),
                    "dataset_id": d.get("Id"),
                    "is_default": bool(d.get("IsDefault")),
                    "health_topic_id": tid,
                }
                for d in payload.get("Datasets", [])
            ]
            if not rows:
                raise ECDCAtlasDataError(
                    f"No datasets found for topic {topic['disease_code']}"
                )
            return rows

        try:
            rows = self._disk_cache(
                f"datasets:{tid}", self._discovery_ttl_days, _produce, use_cache
            )
        except ECDCAtlasDataError as e:
            raise ECDCAtlasDataError(
                f"Could not list datasets for '{disease}': {e}"
            ) from e
        df = pd.DataFrame(rows).sort_values("dataset_id").reset_index(drop=True)
        self._datasets_cache[tid] = df
        return df.copy()

    def list_measures(
        self, disease: str, dataset: str | int | None = None, use_cache: bool = True
    ) -> pd.DataFrame:
        """
        Return the indicators/measures available for a topic dataset.

        Columns include ``measure_id``, ``measure`` (label), ``code``,
        ``measure_type`` (``I`` = indicator/count, ``Q`` = distribution),
        ``unit`` and the available ``resolutions`` (geo level x time unit).
        """
        topic = self._resolve_topic(disease)
        tid = int(topic["health_topic_id"])
        ds = self._resolve_dataset(topic, dataset, temporal="annual")
        key = (tid, int(ds["dataset_id"]))
        if key in self._measures_cache:
            return self._measures_cache[key].copy()

        def _produce() -> list[dict]:
            payload = self._get_json(
                "GetIndicatorMeasuresForHealthTopicAndDataset",
                {"healthTopicId": tid, "datasetId": int(ds["dataset_id"])},
            )
            rows = []
            for m in payload.get("Measures", []):
                resolutions = (m.get("ResolutionList") or {}).get("Resolutions") or []
                rows.append(
                    {
                        "measure_id": m.get("Id"),
                        "measure": m.get("Label"),
                        "code": m.get("Code"),
                        "measure_type": m.get("Type"),
                        "unit": m.get("Unit"),
                        "is_default": bool(m.get("IsDefault")),
                        "resolutions": [
                            {
                                "geo_level": int(r.get("GeoLevelNumber", 0)),
                                "geo_level_label": r.get("GeoLevelLabel"),
                                "time_unit_code": r.get("TimeUnitCode"),
                                "time_unit": r.get("TimeUnitLabel"),
                            }
                            for r in resolutions
                        ],
                    }
                )
            if not rows:
                raise ECDCAtlasDataError(
                    f"No measures found for {topic['disease_code']} dataset "
                    f"{ds['dataset_code']}"
                )
            return rows

        try:
            rows = self._disk_cache(
                f"measures:{tid}:{ds['dataset_id']}",
                self._discovery_ttl_days,
                _produce,
                use_cache,
            )
        except ECDCAtlasDataError as e:
            raise ECDCAtlasDataError(
                f"Could not list measures for '{disease}': {e}"
            ) from e
        df = pd.DataFrame(rows)
        self._measures_cache[key] = df
        return df.copy()

    # ------------------------------------------------------------------
    # Dataset / measure / resolution resolution
    # ------------------------------------------------------------------

    def _resolve_dataset(
        self,
        topic: dict,
        dataset: str | int | None,
        temporal: str = "annual",
    ) -> dict:
        datasets = self.list_datasets(topic["disease_code"])
        if dataset is not None:
            if isinstance(dataset, int):
                hit = datasets[datasets["dataset_id"] == dataset]
            else:
                hit = datasets[datasets["dataset_code"] == dataset]
            if hit.empty:
                raise ValueError(
                    f"Dataset '{dataset}' not available for "
                    f"{topic['disease_code']}. Use list_datasets()."
                )
            return hit.iloc[0].to_dict()
        if temporal == "weekly":
            weekly = datasets[datasets["dataset_code"].str.contains("WEEKLY", na=False)]
            if weekly.empty:
                raise ValueError(
                    f"No weekly dataset is published for "
                    f"{topic['disease_code']}. Use temporal='annual' or, "
                    "for West Nile season tables, get_wnf_season_report()."
                )
            current = weekly[
                weekly["dataset_code"].str.startswith(self.CURRENT_DATASET_PREFIX)
            ]
            chosen = current if not current.empty else weekly
            return chosen.iloc[0].to_dict()
        # annual: prefer CURRENT.GENERAL, else the topic default dataset
        general = datasets[datasets["dataset_code"] == "CURRENT.GENERAL"]
        if not general.empty:
            return general.iloc[0].to_dict()
        default = datasets[datasets["is_default"]]
        if default.empty:
            default = datasets
        return default.iloc[0].to_dict()

    def _resolve_measure(
        self,
        topic: dict,
        ds: dict,
        measure: str | int | None,
    ) -> tuple[dict, list[int]]:
        """Return (representative measure row, ids to request).

        Datasets publish one measure per (label, population) pair — e.g.
        dengue has three "Reported cases" measures (All / Locally acquired
        / Travel-associated cases) — so a label match resolves to *all*
        matching ids and the populations are separated client-side.
        """
        measures = self.list_measures(topic["disease_code"], ds["dataset_id"])
        if isinstance(measure, int) or (isinstance(measure, str) and measure.isdigit()):
            mid = int(measure)
            hit = measures[measures["measure_id"] == mid]
            if hit.empty:
                raise ValueError(
                    f"Measure id {mid} not available. Use list_measures()."
                )
            return hit.iloc[0].to_dict(), [mid], None
        matched = pd.DataFrame()
        matched_by_label = False
        if isinstance(measure, str) and measure:
            if measure in MEASURE_ALIASES:
                label = MEASURE_ALIASES[measure]
                matched = measures[measures["measure"] == label]
                if matched.empty:
                    matched = measures[
                        measures["measure"].str.contains(label, case=False, na=False)
                    ]
            else:
                label = measure
                matched = measures[measures["measure"] == measure]
                if matched.empty:
                    matched = measures[
                        measures["measure"].str.contains(measure, case=False, na=False)
                    ]
            matched_by_label = not matched.empty
        if matched.empty:
            default = measures[measures["is_default"]]
            if default.empty:
                default = measures[measures["measure_type"] == "I"]
            if default.empty:
                default = measures
            matched = default
            if isinstance(measure, str) and measure:
                logger.info(
                    "Measure '%s' not found for this dataset; using the "
                    "default measure instead.",
                    measure,
                )
        chosen = matched.iloc[0].to_dict()
        ids = [int(i) for i in matched["measure_id"]]
        if matched_by_label:
            label_filter = label
        else:
            # fell back to the default measure: restrict the result to
            # the chosen measure's label (defaults may span populations)
            label_filter = chosen["measure"]
        return chosen, ids, label_filter

    def _resolve_geo_level(
        self, measure: dict, admin_level: str, time_unit_code: str
    ) -> tuple[str, str]:
        """Return (geoLevelNumber, timeUnit param) for the query.

        Geo-level numbering is dataset-specific; the authoritative mapping
        ships with each measure's ``ResolutionList`` (e.g. WNF weekly:
        1 = NUTS3/GAUL1, 2 = Country; CURRENT.GENERAL: 1 = Country).
        """
        want_sub = admin_level.lower() in {"nuts3", "subnational", "region"}
        resolutions = measure.get("resolutions") or []
        time_unit_param = _TIME_UNIT_PARAM.get(time_unit_code, "Year")
        candidates = [
            r for r in resolutions if r.get("time_unit_code") == time_unit_code
        ] or resolutions
        for r in candidates:
            label = (r.get("geo_level_label") or "").casefold()
            is_country = "country" in label
            if want_sub and not is_country:
                return str(r["geo_level"]), time_unit_param
            if not want_sub and is_country:
                return str(r["geo_level"]), time_unit_param
        # Fallback: ResolutionList missing or unlabelled.
        if candidates and isinstance(candidates[0].get("geo_level"), int):
            return str(candidates[0]["geo_level"]), time_unit_param
        return ("2" if want_sub else "1"), time_unit_param

    # ------------------------------------------------------------------
    # Data queries
    # ------------------------------------------------------------------

    def _resolve_geo_codes(self, countries: list[str] | None) -> list[str]:
        if not countries:
            return []
        all_codes = {**COUNTRIES, **EU_NEIGHBOURING_COUNTRIES}
        codes: list[str] = []
        for c in countries:
            c_up = c.strip()
            if c_up.upper() in all_codes:
                codes.append(c_up.upper())
                continue
            fold = c_up.casefold()
            for code, name in all_codes.items():
                if name.casefold() == fold:
                    codes.append(code)
                    break
            else:
                raise ValueError(
                    f"Unknown country '{c}'. Use an ISO 3166-1 alpha-2 code "
                    f"({', '.join(sorted(all_codes))}) or a country name."
                )
        return sorted(set(codes))

    def get_disease_data(
        self,
        disease: str,
        countries: list[str] | str | None = None,
        admin_level: str = "country",
        temporal: str = "annual",
        measure: str | int | None = "cases",
        population: str | None = None,
        years: list[int] | None = None,
        weeks: list[str] | None = None,
        dataset: str | int | None = None,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """
        Fetch real surveillance data for a disease from the Atlas API.

        Args:
            disease: Atlas topic code (``"WNF"``, ``"DENGUE"``), label
                (``"West Nile virus infection"``) or a common alias
                (``"West Nile virus"``, ``"Zika"``).
            countries: ISO 3166-1 alpha-2 codes or country names to
                restrict the query to (None = all reporting countries).
            admin_level: ``"country"`` or ``"nuts3"`` (subnational
                NUTS3/GAUL1, where the dataset publishes it).
            temporal: ``"annual"`` (default; ``CURRENT.GENERAL`` dataset)
                or ``"weekly"`` (seasonal weekly dataset, when published).
                Note: the WNF weekly dataset is currently empty upstream —
                use :meth:`get_wnf_season_report` for weekly WNF data.
            measure: ``"cases"`` (reported cases), ``"notification_rate"``,
                ``"age_standardised_rate"``, ``"population"``,
                ``"confirmed_cumulative"``, a measure label, or a measure
                id. All populations published for the selected measure are
                returned (use ``population`` to keep one, or filter on the
                ``measure_population`` column). Falls back to the dataset's
                default measure.
            population: Filter on ``MeasurePopulation`` (e.g.
                ``"All cases"``, ``"Locally acquired cases"``,
                ``"Travel-associated cases"``, ``"Confirmed cases"``).
                None keeps all populations.
            years: Time codes for annual queries (e.g. ``[2023, 2024]``).
                None = all available years.
            weeks: ISO week codes for weekly queries
                (e.g. ``["2025-W30"]``). None = all available weeks.
            dataset: Explicit dataset code or id override (see
                :meth:`list_datasets`).
            use_cache: Use the on-disk response cache (24h TTL).

        Returns
        -------
        pd.DataFrame
            Tidy frame with columns ``health_topic_code``, ``health_topic``,
            ``dataset_id``, ``measure_id``, ``measure``,
            ``measure_population``, ``measure_type``, ``unit``,
            ``region_code``, ``region_name``, ``country_code``,
            ``time_code``, ``value``, ``n_missing``.
            ``df.attrs["attribution"]`` carries the required ECDC credit.
        """
        topic = self._resolve_topic(disease)
        ds = self._resolve_dataset(topic, dataset, temporal=temporal)
        chosen, measure_ids, label_filter = self._resolve_measure(topic, ds, measure)

        resolutions = chosen.get("resolutions") or []
        time_unit_code = (
            resolutions[0]["time_unit_code"]
            if resolutions
            else ("W" if temporal == "weekly" else "Y")
        )
        geo_level, time_unit = self._resolve_geo_level(
            chosen, admin_level, time_unit_code
        )

        if isinstance(countries, str):
            countries = [countries]
        geo_codes = self._resolve_geo_codes(countries)
        if temporal == "weekly":
            time_codes = list(weeks or [])
        else:
            time_codes = [str(y) for y in (years or [])]

        params = {
            "healthTopicId": int(topic["health_topic_id"]),
            "datasetId": int(ds["dataset_id"]),
            # Only single explicit ids are passed through; label matches
            # span several measure ids (one per population) and the Atlas
            # API reliably returns every measure for the type(s) when
            # measureIds is empty — populations are filtered client-side.
            "measureIds": str(measure_ids[0]) if len(measure_ids) == 1 else "",
            "measureTypes": "I,Q",
            "timeCodes": ",".join(time_codes),
            "geoCodes": ",".join(geo_codes),
            "geoLevel": geo_level,
            "timeUnit": time_unit,
            "isPivotByTimePeriod": "false",
        }

        def _produce() -> list[dict]:
            payload = self._get_json("GetMeasuresResults", params)
            return payload.get("MeasureResults", [])

        key = "results:" + json.dumps(params, sort_keys=True)
        raw_rows = self._disk_cache(key, self._cache_ttl_days, _produce, use_cache)

        rows = []
        for r in raw_rows:
            value = r.get("N")
            if value is None:
                value = r.get("XValue")
            rows.append(
                {
                    "health_topic_code": topic["disease_code"],
                    "health_topic": r.get("HealthTopicName", topic["disease"]),
                    "dataset_id": ds["dataset_id"],
                    "measure_id": r.get("MeasureId"),
                    "measure": r.get("MeasureLabel"),
                    "measure_population": r.get("MeasurePopulation"),
                    "measure_type": r.get("MeasureType"),
                    "unit": r.get("MeasureUnit"),
                    "region_code": r.get("dGeoMnemonic"),
                    "region_name": r.get("GeoLabel"),
                    "country_code": r.get("GeoCountry"),
                    "time_code": r.get("TimeCode"),
                    "value": value,
                    "n_missing": r.get("NMissing"),
                }
            )
        df = pd.DataFrame(rows)
        if not df.empty:
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            if label_filter is not None:
                exact = df["measure"] == label_filter
                if exact.any():
                    df = df[exact]
                else:
                    df = df[
                        df["measure"].str.contains(label_filter, case=False, na=False)
                    ]
            if population is not None:
                df = df[
                    df["measure_population"].str.casefold() == population.casefold()
                ]
            df = df.reset_index(drop=True)
        df.attrs["attribution"] = ATTRIBUTION
        df.attrs["source"] = "ECDC Surveillance Atlas (AtlasService REST)"
        return df

    def get_summary_statistics(
        self,
        disease: str,
        years: list[int] | None = None,
        population: str | None = "All cases",
        measure: str | int | None = "cases",
    ) -> pd.DataFrame:
        """
        Per-country totals for a disease (sum of ``cases`` by country-year).

        Thin convenience wrapper over :meth:`get_disease_data`.
        """
        df = self.get_disease_data(
            disease,
            admin_level="country",
            measure=measure,
            population=population,
            years=years,
        )
        if df.empty:
            return df
        return (
            df.groupby(
                ["health_topic_code", "country_code", "time_code"], as_index=False
            )["value"]
            .sum()
            .rename(columns={"value": "total_cases"})
        )

    # ------------------------------------------------------------------
    # West Nile virus monthly reports (NUTS3/GAUL1 season tables)
    # ------------------------------------------------------------------

    def get_wnf_season_report(self, year: int, use_cache: bool = True) -> pd.DataFrame:
        """
        Return the NUTS3/GAUL1-level WNF human-case table for a season.

        Parses the machine-readable table embedded in the archived ECDC
        West Nile monthly report for ``year`` (available for recent
        seasons — check :meth:`list_wnf_season_reports`). Counts are
        locally acquired human cases per region for the whole season.

        Args:
            year: Transmission season year (e.g. ``2025``).
            use_cache: Cache the report HTML (30-day TTL; archived
                seasons are immutable).

        Returns
        -------
        pd.DataFrame
            Columns: ``season``, ``region_group``, ``country``,
            ``region_name``, ``region_code`` (NUTS3/GAUL1), ``cases``.
        """
        url = f"{self.WNV_MONTHLY_ARCHIVE}/wnv-{year}.html"

        def _produce() -> str:
            try:
                resp = self._session.get(url, timeout=self.timeout)
                resp.raise_for_status()
            except requests.exceptions.RequestException as e:
                raise ECDCAtlasDataError(
                    f"Could not download the WNF {year} season report "
                    f"({url}): {e}. Check available seasons with "
                    "list_wnf_season_reports()."
                ) from e
            return resp.text

        html = self._disk_cache(f"wnv-report:{year}", 30.0, _produce, use_cache)
        if not isinstance(html, str) or not html:
            raise ECDCAtlasDataError(f"Empty WNF {year} report download.")
        data = self._extract_datatable(html, url)
        rows = []
        n_rows = len(data[0])
        for i in range(n_rows):
            try:
                rows.append(
                    {
                        "season": int(year),
                        "region_group": str(data[0][i]),
                        "country": str(data[1][i]),
                        "region_name": str(data[2][i]),
                        "region_code": str(data[3][i]),
                        "cases": int(data[4][i]),
                    }
                )
            except (ValueError, TypeError, IndexError):
                continue  # skip totals/footers
        df = pd.DataFrame(rows)
        if df.empty:
            raise ECDCAtlasDataError(
                f"No NUTS3/GAUL1 table found in the WNF {year} report."
            )
        df = df.sort_values(["country", "cases"], ascending=[True, False]).reset_index(
            drop=True
        )
        df.attrs["attribution"] = ATTRIBUTION
        df.attrs["source"] = (
            "ECDC West Nile virus monthly report, season " f"{year} ({url})"
        )
        return df

    @staticmethod
    def _extract_datatable(html: str, url: str) -> list[list]:
        """Extract the DT htmlwidget data arrays from a report page.

        The report embeds its NUTS3/GAUL1 table as a DataTables htmlwidget
        JSON blob (``x.data`` = list of column arrays). The blob is the
        one whose 4th column looks like NUTS3/GAUL1 region codes.
        """
        blobs = re.findall(
            r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',
            html,
            re.S,
        )
        code_re = re.compile(r"^[A-Z]{2}[A-Z0-9]{2,}$")
        for raw in blobs:
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            data = (obj.get("x") or {}).get("data")
            if not isinstance(data, list) or len(data) < 5:
                continue
            if not all(isinstance(col, list) for col in data[:5]):
                continue
            codes = [c for c in data[3] if isinstance(c, str)]
            if codes and sum(bool(code_re.match(c)) for c in codes) >= 0.5 * len(codes):
                return data
        raise ECDCAtlasDataError(
            f"Could not locate the embedded data table in {url}. "
            "The report layout may have changed."
        )

    def list_wnf_season_reports(
        self, first_year: int = 2019, last_year: int | None = None
    ) -> pd.DataFrame:
        """
        Probe the WNF monthly-report archive for available seasons.

        The archive (wnv-monthly.ecdc.europa.eu/archive/wnv-{year}.html)
        only hosts recent seasons; summaries for older seasons (2011-)
        are published on the ECDC historical-data page. Probing results
        are cached for 7 days.
        """
        if last_year is None:
            last_year = datetime.now().year

        def _produce() -> list[dict]:
            rows = []
            for year in range(first_year, last_year + 1):
                url = f"{self.WNV_MONTHLY_ARCHIVE}/wnv-{year}.html"
                try:
                    resp = self._session.head(url, timeout=30, allow_redirects=True)
                    if resp.status_code == 405:  # HEAD not allowed
                        resp = self._session.get(url, timeout=30, stream=True)
                        resp.close()
                    ok = resp.status_code == 200
                except requests.exceptions.RequestException:
                    ok = False
                rows.append({"season": year, "report_url": url, "available": ok})
            return rows

        rows = self._disk_cache(
            f"wnv-seasons:{first_year}:{last_year}",
            self._discovery_ttl_days,
            _produce,
        )
        return pd.DataFrame(rows)

    # ------------------------------------------------------------------
    # Travel-associated dengue (place-of-infection CSVs)
    # ------------------------------------------------------------------

    def get_dengue_travel_cases(
        self,
        period: str = "all",
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """
        Return travel-associated dengue cases by place of infection.

        Downloads the CSV tables published on the ECDC dengue traveller
        surveillance page (rates per 100 000 arriving travellers with
        Clopper-Pearson CIs, based on EpiPulse Cases data).

        Args:
            period: ``"current"`` (single latest reporting year),
                ``"five_year"`` (five-year aggregate) or ``"all"``
                (both, in a long frame with a ``period`` column).
            use_cache: Cache the CSVs (7-day TTL).

        Returns
        -------
        pd.DataFrame
            Columns: ``period``, ``place_of_infection``, ``cases``,
            ``rate_lower``/``rate_per_100k_travellers``/``rate_upper``.
        """
        files = {
            "five_year": "travel_associated_dengue_cases_2020-2024.csv",
            "current": "travel_associated_dengue_cases_2024.csv",
        }
        if period not in (*files, "all"):
            raise ValueError("period must be 'current', 'five_year' or 'all'")
        wanted = ["current", "five_year"] if period == "all" else [period]

        frames = []
        for name in wanted:
            fname = files[name]

            def _produce(fname=fname) -> str:
                url = f"{self.DENGUE_TRAVEL_BASE}/{fname}"
                try:
                    resp = self._session.get(url, timeout=self.timeout)
                    resp.raise_for_status()
                except requests.exceptions.RequestException as e:
                    raise ECDCAtlasDataError(
                        f"Could not download {url}: {e}. ECDC may have "
                        "renamed the dataset after a reporting update."
                    ) from e
                return resp.text

            text = self._disk_cache(f"dengue-travel:{fname}", 7.0, _produce, use_cache)
            from io import StringIO

            csv = pd.read_csv(
                StringIO(text), encoding="utf-8-sig", skipinitialspace=True
            )
            rename = {
                "countryName": "place_of_infection",
                "NumberOfCases": "cases",
                "ClopperPearsonLower": "rate_lower",
                "InfectionRate": "rate_per_100k_travellers",
                "ClopperPearsonUpper": "rate_upper",
            }
            csv = csv.rename(columns=rename)
            for col in (
                "cases",
                "rate_lower",
                "rate_per_100k_travellers",
                "rate_upper",
            ):
                if col in csv.columns:
                    csv[col] = pd.to_numeric(csv[col], errors="coerce")
            label = name if name == "current" else "five_year"
            csv.insert(0, "period", label)
            frames.append(csv)
        df = pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
        df.attrs["attribution"] = ATTRIBUTION
        df.attrs["source"] = (
            "ECDC travel-associated dengue surveillance "
            "(https://www.ecdc.europa.eu/en/dengue/surveillance/"
            "dengue-virus-infections-travellers)"
        )
        return df


# Convenience functions -------------------------------------------------


def get_ecdc_atlas_diseases() -> pd.DataFrame:
    """Get the full Atlas health-topic catalogue."""
    return ECDCAtlasAccessor().list_health_topics()


def get_ecdc_arbovirus_data(
    disease: str,
    countries: list[str] | None = None,
    years: list[int] | None = None,
    population: str | None = None,
) -> pd.DataFrame:
    """
    Convenience wrapper: annual Atlas surveillance data for an arbovirus.

    >>> get_ecdc_arbovirus_data("Dengue", years=[2024])
    """
    return ECDCAtlasAccessor().get_disease_data(
        disease,
        countries=countries,
        years=years,
        population=population,
        admin_level="country",
        measure="cases",
    )
