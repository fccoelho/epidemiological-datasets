# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Added a dependency-light `DataValidator` and `ValidationReport` for common
  DataFrame quality checks, including required columns, types, ranges, missing
  values, duplicate keys, and parseable dates.
- `epidatasets.utils.to_geodataframe()` turns a table with latitude/longitude columns into a GeoDataFrame of points (default CRS EPSG:4326). Rows with missing, non-numeric or out-of-range coordinates are dropped with a warning that reports how many (or raise a `ValueError` with `drop_invalid=False`); the input frame and its index are left unchanged. Needs the optional `geo` extra and gives a clear install message without it. First step toward geospatial support (#26).
- `ecdc_atlas` accessor rewritten on the **real ECDC Surveillance Atlas REST API** (`atlas.ecdc.europa.eu/public/AtlasService/rest`, unauthenticated JSON, same backend as the Atlas GUI and ECDC's `EpiSignalDetection` R package): live health-topic/dataset/measure discovery with offline fallback to a verified 78-topic catalogue, `get_disease_data()` returning tidy real TESSy-based incidence for any of the 79 topics (including the arboviruses West Nile, dengue, chikungunya, Zika, TBE, CCHF, Rift Valley and yellow fever) with country or NUTS3/GAUL1 resolution, annual and weekly-seasonal temporalities, measure selection (cases / notification rate / age-standardised rate / population) and `MeasurePopulation` filtering (e.g. `"Locally acquired cases"` vs `"Travel-associated cases"`), disk-cached responses (24h data TTL, 7-day discovery TTL, schema-versioned keys), `get_summary_statistics()`, `get_wnf_season_report()` parsing the NUTS3/GAUL1 case table embedded in the ECDC West Nile monthly reports (`wnv-monthly.ecdc.europa.eu`, seasons 2024+), `list_wnf_season_reports()` archive probing, and `get_dengue_travel_cases()` for the travel-associated dengue CSVs by place of infection. All frames carry the mandatory ECDC attribution in `df.attrs`. Mocked `responses` tests with payloads captured from the live API plus live smoke tests behind `@pytest.mark.external_api` (all verified against the live API: France 4,877 dengue cases in 2024, Italy 794 WNF cases in 2025).
- `epipulse` accessor made honest and useful: the fictional `epipulse.ecdc.europa.eu/api/v1` endpoint, placeholder synthetic `get_cases()` frames and event stubs are gone. `get_cases()` now delegates aggregate queries to the real ECDC Atlas API (documented as such), `get_events()`/`get_line_list()` raise `EpiPulseAccessError` with actionable guidance (EpiPulse registration / `data.access@ecdc.europa.eu` request), the catalogue now includes the arboviruses under EpiPulse surveillance, and the fake `~/.nanobot` API-key config lookup was removed.

### Changed

- `ecdc` accessor (`ECDCOpenDataAccessor`) is now a thin backwards-compatible wrapper delegating to the real `ecdc_atlas` accessor — its previous implementation generated synthetic random data for every query. All data methods emit `DeprecationWarning` pointing to `get_source("ecdc_atlas")`; convenience functions (`get_ecdc_disease_data`, ...) keep working with real data.
- README Europe section corrected: the ECDC entry now documents the real ECDC Surveillance Atlas accessor (weekly WNF seasonal data, annual arbovirus incidence) instead of implying open data from a placeholder module, and EpiPulse marks aggregate-vs-registration access.

### Removed

- All synthetic sample-data generators from `ecdc_atlas`, `ecdc_opendata` and `epipulse` (random `np.random`/`random` surveillance frames, fabricated AMR tables, hardcoded country centroids). Queries against unreachable upstreams now raise (`ECDCAtlasDataError` / `EpiPulseAccessError`) instead of returning fabricated frames.

### Fixed

- CI is green again: the `test` job now runs with `SKIP_EXTERNAL_TESTS=true` so live-API smoke tests (which cannot reach their upstreams from GitHub runners) skip there while staying exercised by the tolerated `test-accessors` job; Python 3.10 was dropped from the CI matrix (`requires-python` is `>=3.11`, so installs on 3.10 always failed) along with the stale 3.10 classifier; and lint pins `ruff==0.15.16`/`mypy==2.1.0` so new linter releases cannot break CI spontaneously. In the code, ~1,200 ruff findings were fixed across `src/` and `tests/` (stray whitespace, PEP 604/585 typing modernization, unused imports/variables/loop variables, missing `raise ... from` exception chaining), the handful of real typing errors in `utils/`, `newsfeeds/` and `_registry` were fixed, and `mypy src/epidatasets/` is green — with `sources/*` temporarily relaxed through a documented per-module override as a gradual-typing ratchet to tighten incrementally.
- `ecdc_atlas.get_disease_data()` read its `value` from the Atlas `N` field. `N` is the number of records behind a cell — the all-cases count of a country-year, or the total of tested isolates for AMR — and is identical for every measure of that cell, while the measure's own value is `YValue`. The two coincide only for the base count measure, so reported cases were right while every other number came back as the record count: measles "Number of deaths" summed to 89,181 for the reporting countries in 2024 instead of 54; notification and age-standardised rates, completeness and vaccination coverage were wrong; every AMR measure but "Total tested isolates" was wrong (percentages up to 37,551); and population splits returned the all-cases total (dengue travel-associated cases in France 2024: 4,877 instead of 4,794). `value` is now `YValue`, and the record count is exposed as `n`.
- `ecdc_atlas.get_disease_data()` now honours `temporal` and `admin_level` row by row. With no `years`/`weeks` the API answers with every granularity it holds, so an annual query for measles returned 11,569 rows mixing annual and monthly time codes (a `sum()` double-counts); only rows at the requested granularity are kept now, and an unrecognised time-code shape raises `ECDCAtlasDataError` instead of passing the mix through. Country-level results no longer include the nested NUTS3/GAUL1 rows some datasets return (dengue "Locally acquired cases" counted France's départements on top of the country total, in `get_summary_statistics()` too); supra-national EU/EEA aggregate rows (null `country_code`) are still included. `admin_level="nuts3"` returns subnational rows only and raises `ValueError` when the topic publishes no subnational resolution, instead of silently returning country rows.
- `ecdc_atlas`: the WNF season report and the travel-associated dengue CSVs are UTF-8 but served without a charset, so `requests` decoded them as ISO-8859-1 — region names came back mangled (`LezhÃ«`) and the CSV's byte-order mark landed on the first column name (`ï»¿countryName`), which made the documented `place_of_infection` column disappear. Both are decoded from the raw bytes now; the cache version was bumped to `v3` so entries written with the wrong decoding are not served again.
- `ecdc_atlas`: measure labels are stripped of trailing whitespace when matching (the `notification_rate` alias resolved to a data-less duplicate of "Notification rate" for measles and returned an empty frame) and in the returned frames; duplicates that differ only by whitespace are told apart by the new `measure_code` column (`ALL.RATE` vs `ALL.LAST12MONTHS.RATE`).
- `ecdc_atlas.get_disease_data()` no longer swaps in the dataset's default measure in silence when a requested `measure` label matches nothing (a query for "Hospital admissions" on a topic that does not publish it answered with reported cases, logged at INFO only). The fallback is kept — generic aliases such as `cases` need it on datasets with other labels — but it is logged as a warning and the returned frame carries `df.attrs["measure_fallback"]` with the requested label, so callers can refuse the substitution. Results requested by measure id are now filtered to that id client-side as well, instead of relying on the API honouring `measureIds`.
- `ecdc_atlas` docstring no longer calls the WNF weekly dataset empty: it holds the 2020 season only, and weekly datasets generally are historical snapshots (influenza and RSV stop at 2023-W46).
- Test suite no longer leaks cached API responses — neither into the developer's real cache nor between tests. Accessors default their cache to `~/.cache/epidatasets/<source>`, so a test that mocks HTTP while using a default accessor persists its fixture payloads there (7-day discovery TTL); the next real dengue query on that machine then saw a single "Reported cases" measure and silently lost the locally-acquired / travel-associated split. Pointing the whole session at one temporary `~` keeps the real cache clean but leaves a shared cache inside a run: `tests/test_accessors.py` sorts before `tests/test_ecdc_atlas.py`, and its one-measure dengue catalogue reached the live `test_live_local_vs_travel_split`. Every test now runs with `~` pointed at its own temporary directory, pinned by `tests/test_cache_isolation.py`.
- `CacheManager` creates the parent directories of its cache. It called `mkdir` without `parents=True`, so on a machine without `~/.cache/epidatasets` yet, building `NewsAggregator()` (default cache `~/.cache/epidatasets/newsfeeds`) failed with `FileNotFoundError` before it could even reject an unknown source; a test only passed because an earlier one had left that directory behind.


## [0.10.0] - 2026-12-03

### Added

- New `eid2` accessor (`EID2Accessor`) for the Enhanced Infectious Diseases Database (EID2, University of Liverpool LUCINDA team): evidence-backed species-species interactions (pathogen-host, vector-host, commensal and mutualistic, 2014 snapshot), species-location records at country and first administrative division level (2014), and updated raw organism interactions with NCBI taxonomic identifiers (2022). Case-insensitive filtering by species/role/classification, publication- and sequence-evidence filters, country/region/species/classification listings, `parse_evidence` helper for `;`-separated NCBI GI / PubMed PMID lists, chunked loading of the ~50 MB 2022 file, and disk caching with 30-day TTL. Bulk CSVs downloaded from FigShare (CC BY 4.0 — cite Wardeh et al. 2015); no API key required. Includes example notebook 51 and mocked network-free tests.

### Fixed

- `singapore_moh` / `singapore_nea`: upstream data.gov.sg outages no longer silently return synthetic sample data (#108). `get_cases()`, `list_epi_weeks()` (and therefore `get_dengue_cases()` / `get_summary()`) now raise `SingaporeMOHDataError`, and `get_dengue_clusters()` (and therefore `get_cluster_summary()`) raises `SingaporeNEADataError`, instead of returning fabricated frames — the outage previously also wrote the synthetic frame to the disk cache, which kept being served for up to a day after the API recovered. Synthetic sample data is now opt-in via `allow_sample=True`, in which case the frame is marked `df.attrs["synthetic"] = True` and never cached; `list_diseases()` keeps its static-list fallback but now marks it `df.attrs["source"] = "static_list"` (live data is marked `"data.gov.sg"`).
- `hk_chp`: `get_covid_situation()` now treats `None` bounds in `date_range` as an open-ended window — `(start, None)` means "from `start` onwards", `(None, end)` means "up to `end`" — instead of silently returning an empty DataFrame (#105).
- `japan_idwr`: `get_by_prefecture()` no longer raises `KeyError: 'prefecture'` when a weekly report is missing one or more sentinel tables — unavailable tables are left empty, matching the tolerance of `get_week()` (#104). The `get_disease_series()` "no data" error also no longer renders `WNone` for open-ended week ranges.
- Added the missing `GMPDAccessor` export to `epidatasets.sources` (`TYPE_CHECKING` imports and `__all__`)

## [0.9.0] - 2026-10-20

### Added

- New `swiss_bag` accessor (`SwissBAGAccessor`) for the Swiss Federal Office of Public Health (BAG) Infectious Diseases Dashboard API: 54 topics / 1,600+ series sets (notifiable diseases, sentinel ILI/ARI, respiratory pathogens, wastewater viral load & sequencing, antimicrobial resistance/consumption) with weekly version listing, set metadata discovery, filtered and all-series (`availableSeriesConfigurations` fan-out) tidy series queries with parsed ISO-like `temporal` column, and cached CSV/JSON bulk exports with version override. National + cantonal (26 cantons) coverage since 2023-11. No API key required.
- New `srag` accessor (`SRAGOpenDataSUSAccessor`) for the Brazilian SRAG surveillance line-level dataset (Sivep-Gripe / e-SUS Notifica, 2019–present) on OpenData SUS: per-year resource discovery, streamed downloads with UTF-8/Latin-1 encoding fallback, chunked/lazy reading with composable filters (state, IBGE municipality, epi-week, lab-confirmed pathogen, outcome, age), weekly counts by geography/pathogen, IBGE municipality↔name resolution, frozen-year permanent caching with 24h TTL for the live year. No API key required.
- New `opendengue` accessor (`OpenDengueAccessor`) for the OpenDengue global dengue case count database: versioned GitHub release downloads (national / highest-spatial / highest-temporal extracts), country lookup with exact, ISO3 and fuzzy name matching, admin-level and date-overlap filtering, location time-series, per-country source series summaries, 30-day caching and `OpenDengueDataError`. Includes the mandatory CC BY 4.0 citation helper.
- New `nhs_prescribing` accessor (`NHSPrescribingAccessor`) for NHS England primary care prescribing data: OpenPrescribing REST API (national/CCG/practice spending by BNF code, prescribing quality measures such as antibiotic stewardship, BNF & org code search, practice/CCG geolocations) plus the NHSBSA English Prescribing Dataset (EPD) monthly bulk CSVs with chunked/lazy reading, BNF hierarchy filtering at all levels and per-month timeseries aggregation. Filesystem cache with 7-day TTL (monthly release cycle) and wrapped `NHSPrescribingAPIError` with retry guidance. No API key required.
- New `opendatasus` accessor (`OpenDataSUSAccessor`) for the OpenDataSUS catalog (dadosabertos.saude.gov.br): dataset discovery, metadata and downloads from the Brazilian Ministry of Health open-data portal (CKAN backend via its Next.js frontend).
- New `japan_idwr` accessor (`JapanIDWRAccessor`) for the Japan Infectious Diseases Weekly Report: prefecture-level weekly surveillance for 88 notifiable and 19 sentinel-reporting diseases.
- New `hk_chp` accessor (`HongKongCHPAccessor`) for Hong Kong Centre for Health Protection open data (data.gov.hk): influenza and COVID-19 situation series.
- `china_cdc` accessor extended into comprehensive mainland-China coverage: NDCPA monthly notifiable disease overviews (including priority-monitored non-notifiable diseases), monthly COVID-19 situation reports and CNIC weekly influenza surveillance (sentinel ILI%, laboratory positivity by type/subtype).
- `china_cdc` accessor: weekly national sentinel surveillance of acute respiratory infections (全国急性呼吸道传染病哨点监测情况) — `list_respiratory_sentinel_reports()` (paginated chinacdc.cn archive, week 46/2024–present), `get_respiratory_sentinel_report(year, week)` (ILI consultation share national/South/North, 11-pathogen PCR positivity for outpatient ILI and hospitalised SARI syndromes, top-3 pathogens by region and age group, narrative; HTML cached under `~/.cache/epidatasets/china_cdc/` with 24h TTL), `get_respiratory_sentinel_surveillance(weeks)` (tidy long positivity table) and `get_respiratory_sentinel_ili(weeks)` (weekly ILI share series); module-level Chinese→English `RESPIRATORY_PATHOGEN_MAP`
- New `newsfeeds` module: RSS/news-feed aggregator with geotagging and spatiotemporal visualization (city/country/US-state gazetteers included).
- New `google_earth_engine` accessor (`GoogleEarthEngineAccessor`) for planetary-scale satellite imagery relevant to epidemiological analyses (requires the `earthengine` extra and GEE credentials).
- Example notebooks 42–50: OpenDataSUS catalog, Japan IDWR, Hong Kong CHP, China comprehensive surveillance (extended with the weekly respiratory sentinel section), news-feed spatiotemporal visualization, NHS prescribing, OpenDengue, SRAG and Swiss BAG IDD
- Mocked HTTP tests (CKAN portal, S3, IBGE and GitHub-release servers) with CSV/zip fixtures, plus live smoke tests gated behind `@pytest.mark.external_api`
- Docs pages `sources/nhs_prescribing.md`, `sources/srag.md`, `sources/opendengue.md`, `sources/swiss_bag.md` and README usage examples

### Changed

- Bumped source count to 41 data sources in the README
- Registered the `nhs_prescribing`, `srag`, `opendengue`, `swiss_bag`, `opendatasus`, `japan_idwr` and `google_earth_engine` entry-points in `pyproject.toml` and their exports in `epidatasets.sources`
- `disease_sh` accessor completed: full error handling, caching tests and docs
- `china_cdc`: article discovery now CrossRef-backed with DOI-based PDF URLs
- `gisaid`: uses `input()` instead of `getpass` for the password prompt in Jupyter
- Fixed the loss of `GoogleEarthEngineAccessor`/`JapanIDWR`/`OpenDataSUS` exports in `epidatasets.sources`

## [0.8.0] - 2026-08-03

### Added

- New `gisaid` accessor (`GISAIDAccessor`) for all 5 GISAID genomic surveillance databases (EpiCoV, EpiFlu, EpiPox, EpiRSV, EpiArbo) via Playwright browser automation with interactive credential prompts, query/metadata/sequence downloads, disk caching and rate limiting (requires the `gisaid` extra)
- New `gmpd` accessor (`GMPDAccessor`) for the Global Mammal Parasite Database: wild mammal host–parasite associations

## [0.7.0] - 2026-07-13

### Added

- New `disease_sh` accessor (`DiseaseShAccessor`) for the disease.sh open API — global/country/state COVID-19 totals, historical time series with date-range filtering, vaccine coverage, and US CDC influenza surveillance (ILINet, Public Health Lab, Clinical Lab). No API key required.
- New `demas` accessor (`DemasAccessor`) for the DEMAS Portal de Dados Abertos do SUS (Brazilian Ministry of Health) — 80+ public health datasets (arboviroses, vacinação, CNES, SISAGUA, vigilância ambiental, saúde indígena) via Swagger-based dataset discovery and paginated data fetching. No API key required.
- Example notebook for the disease.sh accessor (`32_disease_sh_COVID19_Influenza.ipynb`)
- Example notebook for the DEMAS accessor (`33_DEMAS_Dados_Abertos_SUS.ipynb`)
- Mocked HTTP tests for both accessors using the `responses` library

### Changed

- Bumped source count to 32 data sources in the docs index and README
- Registered `disease_sh` and `demas` entry-points and keywords in `pyproject.toml`
- Synced `__init__.py` runtime `__version__` with the package version

## [0.5.0] - 2026-06-22

### Added

- New `nz_health` accessor (`NZHealthAccessor`) for New Zealand health statistics from Stats NZ and Health NZ | Te Whatu Ora (mortality, life tables, hospital events, immunisation coverage)
- Shared `PDFParser` utility reused across PDF-based accessors
- Example notebook for the InfoDengue accessor (`18_InfoDengue_Brazilian_Arbovirus_Surveillance.ipynb`)
- Example notebook for the NZ Health accessor (`25_New_Zealand_Health_Data.ipynb`)

### Changed

- Moved `pdfplumber` to core dependencies
- Refactored 4 accessors to use the shared `PDFParser`
- Updated README to reflect 24 data sources and the implemented NZ Health accessor
- Expanded mkdocs navigation to include all example notebooks

### Fixed

- Eurostat country/year filtering, invalid indicator codes, and notebook visualization
- Colombia INS bulletin URLs
- RespiCast data source and fetching mechanism

## [0.3.1] - 2026-04-20

### Fixed

- Changed `ghoclient` dependency from git URL to PyPI version constraint (`>=1.0.4`)

## [0.3.0] - 2026-04-20

### Removed

- Deleted redundant `scripts/` directory (24 files) fully superseded by `src/epidatasets/`
- Deleted duplicate `examples/` directory (content preserved in `docs/examples/`)
- Deleted stale `issues/` directory (5 issue-tracking markdown files)
- Added `coverage.xml` to `.gitignore`

### Changed

- Flattened `docs/docs/` into `docs/` to remove unnecessary nesting
- Explicitly listed all 27 example notebooks in mkdocs navigation

### Fixed

- Fixed outdated `scripts.accessors.*` docstring references in 6 source files
- Fixed outdated `scripts.accessors.*` imports in 3 example notebooks
- Repaired broken notebooks: added missing `outputs` fields, fixed malformed JSON
- Fixed `PAOHAccessor` -> `PAHOAccessor` typo in docs/sources/paho.md

### Added

- GitHub Actions workflow for Python package publishing

## [0.2.0] - 2026-04-19

### Changed

- **Package renamed** from `epidemiological-datasets` / `epi_data` to **`epidatasets`**
- Consolidated all 21 data source accessors into `src/epidatasets/sources/`
- All accessors now inherit from `BaseAccessor` abstract base class
- Sources are discovered at runtime via pluggable entry-points registry
- Utilities split into focused submodules (`cache`, `rate_limit`, `geo`, `validation`, `io`)
- Heavy dependencies made optional (`[who]`, `[brazil]`, `[eurostat]`, `[climate]`, `[geo]`, `[viz]`, `[genomics]`, `[cli]`, `[worldbank]`, `[all]`)
- CI workflow updated for new package structure

### Added

- `BaseAccessor` ABC with `source_name`, `source_description`, `source_url` class variables
- Plugin registry (`_registry.py`) with `get_source()`, `list_sources()`, `reload_registry()`
- CLI: `epidatasets sources`, `epidatasets info <source>`, `epidatasets countries <source>`
- 21 entry-points registered in `pyproject.toml`
- MkDocs documentation with `mkdocs-jupyter` and `mkdocstrings` (32 doc pages)
- `.readthedocs.yaml` for ReadTheDocs integration
- Per-source API documentation stubs
- `test_registry.py` for plugin registry tests
- `test_utils.py` for utility module tests

### Removed

- Old `src/epi_data/` package (replaced by `src/epidatasets/`)
- `indexdir/` (empty directory)
- `main()` functions and `__main__` blocks from accessor scripts

## [0.1.0] - 2024-03-14

### Added
- Initial release with scripts-based accessors for 21 data sources
- Project documentation
- Repository structure, CI, issue templates
- Example Jupyter notebooks

[Unreleased]: https://github.com/fccoelho/epidemiological-datasets/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/fccoelho/epidemiological-datasets/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/fccoelho/epidemiological-datasets/releases/tag/v0.1.0
