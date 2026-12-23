# 🌍 Epidatasets

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/pypi/v/epidatasets?style=flat-square&logo=pypi&color=blue" alt="PyPI">
  <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT">
  <img src="https://img.shields.io/badge/Code%20Style-Black-black.svg" alt="Code style: Black">
  <a href="https://epidbot.kwar-ai.com.br">
    <img src="https://img.shields.io/badge/EpidBot-Ready-brightgreen.svg?logo=robot&logoColor=white" alt="EpidBot Ready">
  </a>
</p>

<p align="center">
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues">
    <img src="https://img.shields.io/github/issues/fccoelho/epidemiological-datasets.svg?style=flat-square&logo=github" alt="Open Issues">
  </a>
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22">
    <img src="https://img.shields.io/github/issues/fccoelho/epidemiological-datasets/help%20wanted?style=flat-square&logo=github&color=orange" alt="Help Wanted">
  </a>
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22">
    <img src="https://img.shields.io/github/issues/fccoelho/epidemiological-datasets/good%20first%20issue?style=flat-square&logo=github&color=brightgreen" alt="Good First Issue">
  </a>
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues?q=is%3Aissue+is%3Aopen+label%3A%22data+source%22">
    <img src="https://img.shields.io/github/issues/fccoelho/epidemiological-datasets/data%20source?style=flat-square&logo=github&color=blue" alt="Data Source Requests">
  </a>
</p>

<p align="center">
  <a href="https://epidemiological-datasets.readthedocs.io">
    <img src="https://readthedocs.org/projects/epidemiological-datasets/badge/?version=latest" alt="Documentation">
  </a>
  <a href="https://github.com/fccoelho/epidemiological-datasets/actions/workflows/ci.yml">
    <img src="https://github.com/fccoelho/epidemiological-datasets/workflows/CI/badge.svg" alt="CI Status">
  </a>
  <a href="https://codecov.io/gh/fccoelho/epidemiological-datasets">
    <img src="https://codecov.io/gh/fccoelho/epidemiological-datasets/branch/main/graph/badge.svg" alt="Code Coverage">
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/github/stars/fccoelho/epidemiological-datasets?style=social" alt="Stars">
  <img src="https://img.shields.io/github/forks/fccoelho/epidemiological-datasets?style=social" alt="Forks">
  <img src="https://img.shields.io/github/contributors/fccoelho/epidemiological-datasets?style=flat-square" alt="Contributors">
</p>

<p align="center">
  <strong>Sponsored by</strong><br>
  <a href="https://kwar-ai.com.br" target="_blank">
    <img src="docs/images/kwar-ai-logo.jpg" alt="Kwar-AI" width="200">
  </a><br>
  <em>AI-powered epidemiological intelligence</em>
</p>

---

> A Python library providing unified access to **43 epidemiological data sources** from around the world, with a plugin registry, CLI, and optional extras for specialized data.

## 📋 Table of Contents

- [Overview](#overview)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Repository Structure](#repository-structure)
- [Available Datasets](#available-datasets)
  - [Global](#global-)
  - [North America](#north-america-)
  - [South America](#south-america-)
  - [Europe](#europe-)
  - [Africa](#africa-)
  - [Asia](#asia-)
  - [Oceania](#oceania-)
- [CLI Usage](#cli-usage)
- [Usage Examples](#usage-examples)
- [Available Sources](#available-sources)
- [FAQ](#faq)
- [Contributing](#contributing)
- [Related Projects](#related-projects)
- [Citation](#citation)
- [License](#license)

## 🎯 Overview

**epidatasets** provides:

- **Unified interface** — A single `get_source()` API to access 43 data sources worldwide
- **Plugin registry** — Sources are discovered at runtime via `entry_points`, making it easy to extend
- **Optional extras** — Install only the dependencies you need (`pip install epidatasets[who,brazil]`)
- **CLI** — Command-line tool for listing sources, inspecting metadata, and querying countries
- **Caching & rate limiting** — Built-in utilities for responsible API usage
- **Reproducible research** — Standardized access to heterogeneous epidemiological datasets

## 📦 Installation

### From PyPI

```bash
pip install epidatasets
```

### With optional extras

```bash
# WHO Global Health Observatory data
pip install epidatasets[who]

# Brazilian DATASUS/SINAN data via PySUS
pip install epidatasets[brazil]

# Eurostat EU health statistics
pip install epidatasets[eurostat]

# Climate/environmental data (Copernicus CDS)
pip install epidatasets[climate]

# Google Earth Engine satellite imagery
pip install epidatasets[earthengine]

# Geospatial visualization
pip install epidatasets[geo]

# Plotting & visualization
pip install epidatasets[viz]

# Genomic data (Pathoplexus)
pip install epidatasets[genomics]

# CLI support
pip install epidatasets[cli]

# World Bank indicators
pip install epidatasets[worldbank]

# Install everything
pip install epidatasets[all]
```

### Development installation

```bash
git clone https://github.com/fccoelho/epidemiological-datasets.git
cd epidemiological-datasets
pip install -e ".[dev,docs]"
```

## 🚀 Quick Start

```python
from epidatasets import get_source, list_sources

# Discover available sources
sources = list_sources()
for name, meta in sorted(sources.items()):
    print(f"{name}: {meta['description']}")

# Get a specific source
paho = get_source("paho")
countries = paho.list_countries()
print(f"PAHO covers {len(countries)} countries")

# Get WHO data (requires: pip install epidatasets[who])
who = get_source("who")
malaria = who.get_indicator(
    indicator="MALARIA_EST_INCIDENCE",
    years=[2020, 2021, 2022],
    countries=["BRA", "IND", "NGA"]
)

# Get OWID COVID-19 data
owid = get_source("owid")
covid = owid.get_covid_data(
    countries=["BRA", "USA", "IND"],
    metrics=["cases", "deaths"]
)
```

## 📁 Repository Structure

```
epidemiological-datasets/
├── src/epidatasets/           # Main Python package
│   ├── __init__.py            # Public API (get_source, list_sources)
│   ├── _base.py               # BaseAccessor ABC
│   ├── _registry.py           # Plugin registry (entry_points)
│   ├── cli.py                 # CLI (typer)
│   ├── newsfeeds/             # RSS/news-feed aggregator + spatiotemporal viz
│   ├── sources/               # 43 data source accessors
│   │   ├── __init__.py
│   │   ├── africa_cdc.py
│   │   ├── cdc_opendata.py
│   │   ├── china_cdc.py
│   │   ├── hk_chp.py
│   │   ├── colombia_ins.py
│   │   ├── copernicus_cds.py
│   │   ├── datasus_pysus.py
│   │   ├── ecdc_atlas.py
│   │   ├── ecdc_opendata.py
│   │   ├── eid2.py
│   │   ├── epipulse.py
│   │   ├── eurostat.py
│   │   ├── global_health.py
│   │   ├── google_earth_engine.py
│   │   ├── healthdata_gov.py
│   │   ├── india_idsp.py
│   │   ├── infodengue_api.py
│   │   ├── malaria_atlas.py
│   │   ├── nhs_prescribing.py
│   │   ├── nz_health.py
│   │   ├── oman_moh.py
│   │   ├── opendengue.py
│   │   ├── owid.py
│   │   ├── paho.py
│   │   ├── pakistan_nih.py
│   │   ├── pathoplexus.py
│   │   ├── respicast.py
│   │   ├── rki_germany.py
│   │   ├── srag_opendata_sus.py
│   │   ├── swiss_bag.py
│   │   ├── ukhsa.py
│   │   └── who_ghoclient.py
│   └── utils/                 # Utilities
│       ├── cache.py           # Caching layer
│       ├── rate_limit.py      # API rate limiting
│       ├── geo.py             # Geospatial helpers
│       ├── validation.py      # Data validation
│       └── io.py              # I/O utilities
├── tests/                     # Test suite
│   ├── sources/
│   ├── utils/
│   ├── conftest.py
│   └── ...
├── docs/                      # MkDocs documentation
│   ├── mkdocs.yml
│   └── docs/
│       ├── index.md
│       ├── installation.md
│       ├── quickstart.md
│       ├── sources/           # Per-source API docs (43 pages)
│       ├── api/               # API reference
│       │   ├── base.md
│       │   ├── registry.md
│       │   ├── cli.md
│       │   └── utils.md
│       └── examples/          # Jupyter notebooks
├── mkdocs.yml                 # Docs config
├── .readthedocs.yaml          # ReadTheDocs config
├── pyproject.toml             # Package configuration
└── README.md
```

## 🌐 Available Datasets

### Global 🌍

| Dataset | Description | Update Frequency | Access Level | Module |
|---------|-------------|------------------|--------------|--------|
| [WHO Global Health Observatory](https://www.who.int/data/gho) | Health indicators by country | Annual | Open | `epidatasets.sources.who_ghoclient` |
| [disease.sh](https://disease.sh/) | Global COVID-19 & influenza statistics (real-time, historical, vaccines) | Real-time | Open | `epidatasets.sources.disease_sh` |
| [Our World in Data - Health](https://ourworldindata.org/health) | COVID-19, vaccination, excess mortality | Daily/Weekly | Open | `epidatasets.sources.owid` |
| [Global Health Data Exchange (GHDx)](http://ghdx.healthdata.org/) | Catalog of health datasets | Varies | Varies | Catalog only |
| [HDX (Humanitarian Data Exchange)](https://data.humdata.org/) | Health in crisis contexts | Real-time | Open | Planned |
| [Global.health](https://global.health/) | Pandemic linelist data | Varies | Open | `epidatasets.sources.global_health` |
| [GMPD (Global Mammal Parasite Database)](https://parasites.nunn-lab.org/) | Wild mammal host-parasite associations (primates, carnivores, ungulates) | Irregular | Open | `epidatasets.sources.gmpd` |
| [EID2 (Enhanced Infectious Diseases Database)](https://eid2.liverpool.ac.uk/) | Global host-pathogen-vector interactions & species-location records (evidence-backed, CC BY 4.0) | Continuous | Open | `epidatasets.sources.eid2` |
| [OpenDengue](https://opendengue.org/) | Global dengue case counts (100+ countries, adm0–adm2, 1924–present; CC BY 4.0) | Monthly | Open | `epidatasets.sources.opendengue` |
| [Malaria Atlas Project](https://malariaatlas.org/) | Malaria prevalence & vector data | Annual | Open | `epidatasets.sources.malaria_atlas` |
| [Copernicus Climate Data Store](https://cds.climate.copernicus.eu/) | Environmental & climate data | Varies | Open | `epidatasets.sources.copernicus_cds` |
| [Google Earth Engine](https://earthengine.google.com/) | Satellite imagery (Landsat, Sentinel-2, MODIS) — vegetation, built-up, water indices | Varies (per-scene) | Free registration | `epidatasets.sources.google_earth_engine` |
| [Pathoplexus](https://pathoplexus.org/) | Pathogen genomic data | Continuous | Open | `epidatasets.sources.pathoplexus` |
| [InfoDengue](https://info.dengue.mat.br/) | Dengue surveillance (Brazil) | Weekly | Open | `epidatasets.sources.infodengue_api` |

### North America 🇺🇸🇨🇦🇲🇽

| Dataset | Description | Update Frequency | Access Level | Module |
|---------|-------------|------------------|--------------|--------|
| [CDC Open Data](https://data.cdc.gov/) | CDC datasets portal (COVID-19, Influenza, NNDSS, CDI) | Varies | Open | `epidatasets.sources.cdc_opendata` |
| [HealthData.gov](https://healthdata.gov/) | US health system data | Weekly | Open | `epidatasets.sources.healthdata_gov` |
| [Statistics Canada - Health](https://www.statcan.gc.ca/en/health) | Canadian health data | Quarterly | Open | Planned |

### South America 🌎

| Dataset | Description | Update Frequency | Access Level | Module |
|---------|-------------|------------------|--------------|--------|
| [SINAN / DATASUS - Brazil](http://portalsinan.saude.gov.br/) | Brazilian notifiable diseases & health system data | Weekly | Open* | `epidatasets.sources.datasus_pysus` |
| [SRAG 2019–2026 (OpenData SUS)](https://dadosabertos.saude.gov.br/dataset/srag-2019-a-2026) | Brazilian severe acute respiratory syndrome line-level surveillance (Sivep-Gripe / e-SUS Notifica) | Weekly | Open | `epidatasets.sources.srag_opendata_sus` |
| [PAHO/WHO Regional Data](https://www.paho.org/en/data) | Pan-American health data | Monthly | Open | `epidatasets.sources.paho` |
| [Chile DEIS](https://deis.minsal.cl/) | Chilean health statistics | Monthly | Open | Planned |
| [Colombia INS](https://www.ins.gov.co/) | Colombian public health data (SIVIGILA) | Weekly | Open | `epidatasets.sources.colombia_ins` |

> *Note: DATASUS access requires `pip install epidatasets[brazil]` (installs PySUS).

### Europe 🇪🇺

| Dataset | Description | Update Frequency | Access Level | Module |
|---------|-------------|------------------|--------------|--------|
| [ECDC EpiPulse](https://epipulse.ecdc.europa.eu/) | European surveillance portal (aggregate case data served via the ECDC Atlas API; line-list/event data by ECDC request) | Daily/Weekly | Registration* | `epidatasets.sources.epipulse` |
| [ECDC Surveillance Atlas](https://atlas.ecdc.europa.eu/) | Real TESSy-based surveillance for 79 topics across EU/EEA countries (annual; weekly seasonal datasets), incl. West Nile, dengue, chikungunya, Zika + WNF NUTS3 season reports and travel-associated dengue data | Weekly/Annual | Open | `epidatasets.sources.ecdc_atlas` |
| [ECDC RespiCast](https://www.ecdc.europa.eu/en/publications-data/european-respiratory-diseases-forecasting-hub-respicast) | Respiratory disease forecasting hub | Weekly | Open | `epidatasets.sources.respicast` |
| [Eurostat Health](https://ec.europa.eu/eurostat/web/health) | EU health statistics | Annual | Open | `epidatasets.sources.eurostat` |
| [UK Health Security Agency](https://www.gov.uk/government/collections/health-protection-data) | UK health data | Weekly | Open | `epidatasets.sources.ukhsa` |
| [NHS England Prescribing (OpenPrescribing + EPD)](https://openprescribing.net/api/) | NHS primary care prescribing: spending, antibiotic stewardship measures, practice-level EPD bulk data | Monthly | Open | `epidatasets.sources.nhs_prescribing` |
| [Robert Koch Institute](https://www.rki.de/EN/Content/infections/epidemiology/data.html) | German surveillance data | Weekly | Open | `epidatasets.sources.rki_germany` |
| [Swiss BAG Infectious Diseases Dashboard](https://idd.bag.admin.ch) | Swiss national & cantonal surveillance: notifiable diseases, sentinel ILI/ARI, wastewater viral load, antimicrobial resistance | Weekly (Wed) | Open | `epidatasets.sources.swiss_bag` |

### Africa 🌍

| Dataset | Description | Update Frequency | Access Level | Module |
|---------|-------------|------------------|--------------|--------|
| [WHO Afro Health Observatory](https://www.afro.who.int/health-topics/health-observatory) | African region health data | Annual | Open | `epidatasets.sources.who_ghoclient` |
| [Africa CDC](https://africacdc.org/) | African public health data (55 AU member states) | Weekly | Open | `epidatasets.sources.africa_cdc` |

### Asia 🌏

| Dataset | Description | Update Frequency | Access Level | Module |
|---------|-------------|------------------|--------------|--------|
| [China CDC Weekly](http://weekly.chinacdc.cn/) | Chinese surveillance data (notifiable diseases, CNIC influenza, weekly multi-pathogen respiratory sentinel ILI/SARI surveillance, monthly overviews, COVID-19) | Weekly | Open | `epidatasets.sources.china_cdc` |
| [Flu Express (data.gov.hk)](https://data.gov.hk/en-data/dataset/hk-dh-chpsebcddr-flu-express) | Hong Kong influenza & COVID-19 surveillance | Weekly | Open | `epidatasets.sources.hk_chp` |
| [IDSP India](https://idsp.nic.in/) | Indian disease surveillance | Weekly | Open* | `epidatasets.sources.india_idsp` |
| [Oman MOH](https://moh.gov.om/en/statistics/annual-health-reports/) | Omani annual health reports (morbidity, mortality, indicators) | Annual | Open | `epidatasets.sources.oman_moh` |
| [Pakistan NIH](https://phb.nih.org.pk/) | Pakistan IDSR weekly surveillance bulletins | Weekly | Open | `epidatasets.sources.pakistan_nih` |
| [Japan IDWR (JIHS)](https://id-info.jihs.go.jp/en/surveillance/idwr/) | Prefecture-level weekly surveillance of notifiable & sentinel diseases (2023+) | Weekly | Open | `epidatasets.sources.japan_idwr` |
| [Korea CDC](https://www.kdca.go.kr/) | Korean disease control data | Weekly | Open | Planned |

### Oceania 🇦🇺🇳🇿

| Dataset | Description | Update Frequency | Access Level | Module |
|---------|-------------|------------------|--------------|--------|
| [Australian Institute of Health and Welfare](https://www.aihw.gov.au/) | Australian health data | Annual | Open | Planned |
| [NZ Ministry of Health](https://www.health.govt.nz/nz-health-statistics) | New Zealand health statistics (mortality, life tables, hospital events, immunisation) | Annual | Open | `epidatasets.sources.nz_health` |

## 💻 CLI Usage

The `epidatasets` CLI provides quick access from the terminal (requires `pip install epidatasets[cli]`):

```bash
# List all available data sources
epidatasets sources

# Show detailed info about a source
epidatasets info who

# List countries covered by a source
epidatasets countries paho
```

News-feed aggregator subcommands:

```bash
epidatasets news feeds                                  # list feeds
epidatasets news fetch --days 30 -o items.csv           # fetch + tag
epidatasets news fetch --query "dengue when:30d" -o dengue.csv
epidatasets news plot items.csv --timeline -o timeline.png
epidatasets news map items.csv -o news_map.html         # interactive HTML
epidatasets news animate items.csv -o news_map.gif      # cumulative GIF
```

## 💡 Usage Examples

### Example 0: Public-health news feeds (early-warning signals)

```python
from epidatasets.newsfeeds import NewsAggregator

agg = NewsAggregator()                       # feeds cached on disk (TTL 6h)
items = agg.fetch(days=30)                   # WHO, PAHO, CDC, CIDRAP, ...
locations = agg.geotag(items)                # country/city mentions -> iso3, lat, lon

agg.plot_timeline(items, by="disease_tags", out="timeline.png")
agg.plot_map(locations, out="news_map.html")
agg.animate_map(locations, out="news_map.gif")
```

Requires `pip install "epidatasets[news,geo]"`. See the
[news-feed aggregator docs](docs/newsfeeds.md) for the full feed
inventory and licensing notes.


### Example 1: WHO Global Health Data

```python
from epidatasets import get_source

who = get_source("who")

# Get malaria incidence data
data = who.get_indicator(
    indicator="MALARIA_EST_INCIDENCE",
    years=[2020, 2021, 2022],
    countries=["BRA", "IND", "NGA"]
)
print(data.head())
```

### Example 2: PAHO Pan-American Health Data

```python
from epidatasets import get_source

paho = get_source("paho")

# List member countries
countries = paho.list_countries()
print(f"Total countries: {len(countries)}")

# Get immunization coverage
coverage = paho.get_immunization_coverage(
    vaccines=['DTP3', 'MCV1'],
    subregion='Southern Cone',
    years=[2020, 2021, 2022]
)

# Compare health indicators
comparison = paho.compare_countries(
    indicator='LIFE_EXPECTANCY',
    countries=['BRA', 'MEX', 'ARG', 'COL'],
    years=[2019, 2020, 2021]
)
```

### Example 3: Eurostat EU Health Statistics

```python
from epidatasets import get_source

eurostat = get_source("eurostat")

# Healthcare expenditure
expenditure = eurostat.get_healthcare_expenditure(
    countries=['DEU', 'FRA', 'ITA'],
    years=list(range(2015, 2024))
)

# Mortality data by cause
mortality = eurostat.get_mortality_data(
    cause_code='COVID-19',
    countries=['DEU', 'FRA', 'ITA'],
    years=[2020, 2021, 2022]
)

# Life expectancy comparison
life_exp = eurostat.get_life_expectancy(
    countries=['DEU', 'FRA', 'ITA', 'ESP'],
    years=[2019, 2020, 2021]
)
```

### Example 4: Our World in Data

```python
from epidatasets import get_source

owid = get_source("owid")

# COVID-19 data for specific countries
covid = owid.get_covid_data(
    countries=['BRA', 'USA', 'IND'],
    metrics=['cases', 'deaths', 'hospitalizations'],
    start_date='2021-01-01',
    end_date='2021-12-31'
)

# Excess mortality estimates
excess = owid.get_excess_mortality(
    countries=['GBR', 'ITA', 'USA'],
    start_date='2020-03-01'
)

# Global summary
summary = owid.get_global_summary()
```

### Example 5: Brazil DATASUS via PySUS

```python
from epidatasets import get_source

datasus = get_source("datasus")

# Access Brazilian notifiable disease data
dengue = datasus.download(
    disease="Dengue",
    years=[2022, 2023],
    states=["RJ", "SP", "MG"]
)
```

### Example 6: Africa CDC Data

```python
from epidatasets import get_source

africa_cdc = get_source("africa_cdc")

# List all 55 African Union member states
countries = africa_cdc.list_countries()

# Get disease outbreaks
ebola = africa_cdc.get_disease_outbreaks(
    disease='EBOLA',
    countries=['CD', 'UG', 'GN']
)

# Vaccination coverage
vax = africa_cdc.get_vaccination_coverage(
    countries=['NG', 'ET', 'ZA'],
    vaccines=['COVID-19', 'Measles']
)
```

### Example 7: RKI Germany Surveillance

```python
from epidatasets import get_source

rki = get_source("rki")

# COVID-19 nowcasting with R estimates
nowcast = rki.get_covid_nowcast(
    date_range=('2022-01-01', '2022-06-30')
)

# Influenza surveillance
flu = rki.get_influenza_data(seasons=['2022/23', '2023/24'])
```

### Example 8: Multi-source Comparison

```python
from epidatasets import get_source, list_sources

# See all available sources
print(list_sources().keys())

# Compare data across sources
who = get_source("who")
owid = get_source("owid")

who_malaria = who.get_indicator(
    indicator="MALARIA_EST_INCIDENCE",
    years=[2022],
    countries=["BRA"]
)

owid_covid = owid.get_covid_data(
    countries=["BRA"],
    metrics=["cases", "deaths"],
    start_date='2022-01-01',
    end_date='2022-12-31'
)
```

### Example 9: disease.sh Global COVID-19 & Influenza

```python
from epidatasets.sources.disease_sh import DiseaseShAccessor, DiseaseShAPIError

ds = DiseaseShAccessor()  # optional: cache_ttl_hours=24 for influenza

# Global COVID-19 totals
totals = ds.get_global_totals()

# Per-country current data (name, ISO-2 or ISO-3)
brazil = ds.get_country_data("BRA")

# Historical time series with date filtering
hist = ds.get_historical(
    country=["USA", "BRA"],
    lastdays=90,
    start_date="2023-01-01",
    end_date="2023-03-01",
)

# Vaccine coverage and US CDC influenza surveillance
vax = ds.get_vaccine_coverage(country="USA", lastdays=60)
ili = ds.get_influenza_ilinet()

# Clear errors: invalid country -> ValueError, API failures -> DiseaseShAPIError
try:
    ds.get_country_data("Atlantis")
except ValueError as e:
    print(e)
```

### Example 10: NHS England Prescribing (OpenPrescribing + EPD)

```python
from epidatasets.sources.nhs_prescribing import NHSPrescribingAccessor

nhs = NHSPrescribingAccessor()  # filesystem cache, 7-day TTL (monthly releases)

# National monthly spending on antibacterials (BNF 5.1)
spending = nhs.get_spending(bnf_code="5.1")

# Spending by CCG/SICBL for a single month
ccg = nhs.get_spending_by_ccg(bnf_code="5.1", year_month="2024-01")

# Practice-level spending within a CCG
practice = nhs.get_spending_by_practice(bnf_code="5.1", ccg_code="15N", year_month="2024-01")

# Prescribing quality measures (e.g. antibiotic stewardship)
measures = nhs.get_measures(measure="ktt9_antibiotics", org_type="practice", org_code="L81001")

# Practice locations for spatial analysis (lat/lon from GeoJSON)
practices = nhs.get_practice_locations(ccg_code="15N")

# NHSBSA English Prescribing Dataset (EPD) bulk CSVs — practice-level,
# SNOMED-coded, ~600M rows/year. Chunked + BNF-filtered reading:
chunks = nhs.get_epd_month(2024, 1, bnf_section="5.1", chunksize=500_000)
for chunk in chunks:  # lazy evaluation for large files
    ...

# Monthly time-series for a single chemical (e.g. amoxicillin)
ts = nhs.get_epd_timeseries("0501013B0", "2024-01", "2024-06")
```

### Example 11: Brazilian SRAG line-level surveillance (Sivep-Gripe)

```python
from epidatasets.sources.srag_opendata_sus import SRAGOpenDataSUSAccessor

srag = SRAGOpenDataSUSAccessor()

# Years available on the OpenData SUS portal
srag.available_years()  # [2019, 2020, ..., 2026]

# One year of line-level records (chunked download + lazy reading;
# 0.5-3 GB per year). All filters are composable:
df = srag.get_year(
    2024,
    state="RJ",                  # residence state
    municipality_code=3304557,   # IBGE municipality (6 or 7 digits)
    week_start=1, week_end=26,   # epidemiological weeks
    pathogen="SARS-CoV-2",       # or "Influenza", "VSR"/"RSV", ...
    outcome="death",             # or "cure"
    age_min=60,
    columns=["DT_NOTIFIC", "SEM_NOT", "SG_UF", "EVOLUCAO"],  # narrow early
)

# Memory-bounded chunk iteration for very large years
for chunk in srag.get_year(2022, chunksize=500_000):
    ...

# Weekly counts by geography and pathogen across years
ts = srag.get_weekly_counts(
    years=[2022, 2023, 2024],
    groupby="state",
    pathogens=["SARS-CoV-2", "Influenza", "VSR"],
)

# IBGE municipality helpers
srag.municipality_name(3304557)          # 'Rio de Janeiro'
srag.municipality_code("São Paulo")      # '3550308'
```

### Example 12: Global dengue surveillance (OpenDengue)

> **Citation required (CC BY 4.0):** Clarke J, Lim A, Gupte P, Pigott DM,
> van Panhuis WG, Brady OJ. *A global dataset of publicly available dengue
> case count data.* Sci Data 11, 296 (2024).
> https://doi.org/10.1038/s41597-024-03120-7

```python
from epidatasets.sources.opendengue import OpenDengueAccessor

od = OpenDengueAccessor()
print(od.citation())  # mandatory citation for CC BY 4.0

# Global extracts: "national", "highest_spatial", "highest_temporal"
global_national = od.get_global(level="national")

# Countries covered (name + ISO3)
od.list_countries()

# Country series with fuzzy name matching and ISO3 codes
bra = od.get_country("Brasil")                      # fuzzy -> BRAZIL
bra = od.get_country(
    "BRA",
    start_date="2015-01-01",
    end_date="2024-12-31",
    admin_level=1,        # state-level series only
)

# One location's time-series
rj = od.get_timeseries("Brazil", admin1="Rio de Janeiro")

# Underlying data-source series per country
od.get_sources(country="India")
```

### Example 13: Host-pathogen interactions (EID2)

> **Citation required (CC BY 4.0):** Wardeh M, Risley C, McIntyre MK,
> Setzkorn C, Baylis M. *Database of host-pathogen and related species
> interactions, and their global distribution.* Sci Data 2, 150049 (2015).
> https://doi.org/10.1038/sdata.2015.49

```python
from epidatasets.sources.eid2 import EID2Accessor

eid2 = EID2Accessor()
print(eid2.list_datasets())  # the 3 FigShare bulk datasets

# Evidence-backed virus interactions involving humans
virus_df = eid2.get_interactions(
    carrier="homo sapiens",
    cargo_classification="Virus",
    has_publications=True,
)

# Where a species has been recorded (country / first admin division)
brazil = eid2.get_locations(country="brazil", classification="Virus")
eid2.list_regions(country="brazil")

# Updated 2022 interactions with NCBI taxonomic IDs
raw = eid2.get_raw_interactions_2022(cargo="zika virus")
```

### Example 14: European arbovirus surveillance (ECDC Atlas)

> **Attribution required:** "Data provided by ECDC based on data reported
> by EU/EEA Member States" (`df.attrs["attribution"]`).

```python
from epidatasets.sources.ecdc_atlas import ECDCAtlasAccessor

atlas = ECDCAtlasAccessor()

# Annual reported dengue cases by EU/EEA country (real TESSy aggregates)
dengue = atlas.get_disease_data("Dengue", years=[2023, 2024])

# Autochthonous transmission only
local = atlas.get_disease_data(
    "Dengue", years=[2024], population="Locally acquired cases"
)

# Italy's record 2025 West Nile season, NUTS3 resolution
wnf = atlas.get_disease_data(
    "West Nile virus", countries=["IT"], years=[2025]
)
wnf_season = atlas.get_wnf_season_report(2025)   # ECDC monthly-report table
atlas.list_wnf_season_reports()                  # seasons in the archive

# Travel-associated dengue by place of infection
travel = atlas.get_dengue_travel_cases(period="all")

# Any other Atlas topic works the same way
measles = atlas.get_disease_data("Measles", years=[2023])
atlas.list_health_topics()                       # 79 topics
```

## 📊 Available Sources

| Source Name | Class | Extra | Description |
|-------------|-------|-------|-------------|
| `africa_cdc` | `AfricaCDCAccessor` | — | Africa CDC public health data (55 AU states) |
| `cdc_opendata` | `CDCOpenDataAccessor` | — | US CDC Open Data portal |
| `china_cdc` | `ChinaCDCAccessor` | — | China surveillance: CDC Weekly, NDCPA monthly overviews, CNIC influenza, weekly respiratory sentinel ILI/SARI positivity, COVID-19 |
| `hk_chp` | `HongKongCHPAccessor` | — | Hong Kong CHP Flu Express & COVID-19 open data |
| `colombia_ins` | `ColombiaINSAccessor` | — | Colombia INS/SIVIGILA surveillance |
| `copernicus_cds` | `CopernicusCDSAccessor` | `[climate]` | Copernicus Climate Data Store |
| `datasus` | `DataSUSAccessor` | `[brazil]` | Brazilian DATASUS/SINAN (via PySUS) |
| `disease_sh` | `DiseaseShAccessor` | — | disease.sh global COVID-19 & influenza statistics |
| `ecdc` | `ECDCOpenDataAccessor` | — | ECDC Open Data (deprecated alias for `ecdc_atlas`) |
| `ecdc_atlas` | `ECDCAtlasAccessor` | — | ECDC Surveillance Atlas REST API: real TESSy-based incidence for 79 topics in EU/EEA countries — arboviruses (West Nile, dengue, chikungunya, Zika, TBE...), annual + weekly seasonal, NUTS3 WNF season reports, travel-associated dengue |
| `epipulse` | `EpiPulseAccessor` | — | ECDC EpiPulse surveillance portal (aggregates via ECDC Atlas API) |
| `eurostat` | `EurostatAccessor` | `[eurostat]` | EU health statistics |
| `global_health` | `GlobalHealthAccessor` | — | Global.health pandemic linelist data |
| `gmpd` | `GMPDAccessor` | — | Global Mammal Parasite Database (wild mammals) |
| `eid2` | `EID2Accessor` | — | EID2 host-pathogen-vector interactions & species distribution (Univ. of Liverpool) |
| `healthdata_gov` | `HealthDataGovAccessor` | — | US HealthData.gov |
| `india_idsp` | `IndiaIDSPAccessor` | — | India IDSP disease surveillance |
| `infodengue` | `InfoDengueAPI` | — | InfoDengue dengue surveillance (Brazil) |
| `japan_idwr` | `JapanIDWRAccessor` | — | Japan IDWR prefecture-level weekly surveillance (2023+) |
| `opendatasus` | `OpenDataSUSAccessor` | — | OpenDataSUS catalog (dadosabertos.saude.gov.br): list datasets, metadata & downloads |
| `malaria_atlas` | `MalariaAtlasAccessor` | — | Malaria Atlas Project data |
| `nhs_prescribing` | `NHSPrescribingAccessor` | — | NHS England prescribing (OpenPrescribing API + NHSBSA EPD bulk CSVs) |
| `opendengue` | `OpenDengueAccessor` | — | Global dengue case counts, 100+ countries (CC BY 4.0 — cite Clarke et al. 2024) |
| `nz_health` | `NZHealthAccessor` | — | New Zealand health statistics (Stats NZ & Health NZ) |
| `oman_moh` | `OmanMOHAccessor` | — | Oman Ministry of Health annual reports |
| `owid` | `OWIDAccessor` | — | Our World in Data (COVID-19, vaccination) |
| `paho` | `PAHOAccessor` | — | PAHO Pan-American health data |
| `pakistan_nih` | `PakistanNIHAccessor` | — | Pakistan NIH IDSR surveillance |
| `pathoplexus` | `PathoplexusAccessor` | `[genomics]` | Pathoplexus pathogen genomic data |
| `respicast` | `RespiCastAccessor` | — | ECDC respiratory disease forecasting |
| `rki` | `RKIGermanyAccessor` | — | Robert Koch Institute (Germany) |
| `srag` | `SRAGOpenDataSUSAccessor` | — | Brazilian SRAG line-level surveillance (Sivep-Gripe / e-SUS Notifica) |
| `swiss_bag` | `SwissBAGAccessor` | — | Swiss BAG IDD: 54 topics, national & cantonal (26 cantons), weekly versions since 2023-11 |
| `ukhsa` | `UKHSAAccessor` | — | UK Health Security Agency |
| `who` | `WHOAccessor` | `[who]` | WHO Global Health Observatory |

## ❓ FAQ

### What is epidatasets?

A Python library providing a unified interface to 43 epidemiological data sources worldwide, installable via `pip install epidatasets`.

### Do I need to install all optional dependencies?

No. The base install covers most sources. Only install extras for sources that need them (e.g., `pip install epidatasets[who]` for WHO GHO data, `pip install epidatasets[brazil]` for DATASUS).

### How do I discover available sources?

```python
from epidatasets import list_sources
print(list_sources())
```

Or from the CLI: `epidatasets sources`

### Are all dataset accessors fully implemented?

Most accessors provide working data retrieval. Some are structured placeholders for sources that require registration or have limited public APIs. Check the [documentation](https://epidatasets.readthedocs.io) for each source's status.

### Can I contribute a new data source?

Yes! Sources are registered via `entry_points` in `pyproject.toml`. See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on adding new accessors.

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

### Quick Links for Contributors

<p align="center">
  <a href="https://github.com/fccoelho/epidemiological-datasets/contribute">
    <img src="https://img.shields.io/badge/🚀%20Start%20Contributing-orange?style=for-the-badge" alt="Start Contributing">
  </a>
</p>

- 📋 [Contributing Guide](CONTRIBUTING.md) - How to get started
- 🐛 [Report a Bug](https://github.com/fccoelho/epidemiological-datasets/issues/new?template=bug_report.yml)
- 💡 [Request a Feature](https://github.com/fccoelho/epidemiological-datasets/issues/new?template=feature_request.yml)
- 🌍 [Request a Data Source](https://github.com/fccoelho/epidemiological-datasets/issues/new?template=new_data_source.yml)
- 💬 [GitHub Discussions](https://github.com/fccoelho/epidemiological-datasets/discussions) - Ask questions, share ideas

### Priority Contributions

1. **New data source accessors** - Especially from underrepresented regions
2. **Example notebooks** - Jupyter notebooks demonstrating data analysis
3. **Documentation** - Translations, improvements, and API docs
4. **Bug fixes** - Check the [issue tracker](https://github.com/fccoelho/epidemiological-datasets/issues)

### Badges for Contributors

<p align="center">
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues?q=is%3Aopen+is%3Aissue+label%3A%22good%20first%20issue%22">
    <img src="https://img.shields.io/github/issues/fccoelho/epidemiological-datasets/good%20first%20issue?style=for-the-badge&logo=github&color=brightgreen" alt="Good First Issues">
  </a>
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues?q=is%3Aopen+is%3Aissue+label%3A%22help+wanted%22">
    <img src="https://img.shields.io/github/issues/fccoelho/epidemiological-datasets/help%20wanted?style=for-the-badge&logo=github&color=orange" alt="Help Wanted">
  </a>
</p>

## 📚 Related Projects

| Project | Description | Repository |
|---------|-------------|------------|
| **PySUS** | Brazilian health data (DATASUS) | [AlertaDengue/PySUS](https://github.com/AlertaDengue/PySUS) |
| **ghoclient** | WHO Global Health Observatory | [fccoelho/ghoclient](https://github.com/fccoelho/ghoclient) |
| **epigrass** | Epidemic simulation | [EpiGrass/epigrass](https://github.com/EpiGrass/epigrass) |
| **epimodels** | Mathematical epidemiology | [fccoelho/epimodels](https://github.com/fccoelho/epimodels) |

## 📊 Statistics
- **Data sources:** 43 registered (via plugin registry)
- **Countries covered:** 100+
- **Optional extras:** 15 (`who`, `brazil`, `eurostat`, `earthengine`, `climate`, `geo`, `viz`, `genomics`, `cli`, `worldbank`, `search`, `scraping`, `gisaid`, `pdf`, `news`)
- **Example notebooks:** 52
- **Documentation:** [epidatasets.readthedocs.io](https://epidatasets.readthedocs.io)

## 📚 Citation

If you use this package in your research, please cite:

```bibtex
@misc{fccoelho_epidatasets,
  author = {Coelho, Flávio Codeço},
  title = {Epidatasets: Python Access to Epidemiological Datasets Worldwide},
  year = {2026},
  publisher = {GitHub},
  journal = {GitHub Repository},
  howpublished = {\url{https://github.com/fccoelho/epidemiological-datasets}}
}
```

For PySUS:
```bibtex
@software{pysus,
  author = {AlertaDengue Team},
  title = {PySUS: Tools for Brazilian Public Health Data},
  url = {https://github.com/AlertaDengue/PySUS}
}
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 💜 Sponsor

<p align="center">
  <b>This project is sponsored by</b>
</p>

<p align="center">
  <a href="https://kwar-ai.com.br" target="_blank">
    <img src="assets/kwar-ai-logo.jpg" alt="Kwar-AI" height="120">
  </a>
</p>

<p align="center">
  <b><a href="https://kwar-ai.com.br">Kwar-AI</a></b> — Intelligence for Epidemiology
</p>

<p align="center">
  AI-powered solutions for disease surveillance and outbreak prediction
</p>

---

## 🙏 Acknowledgments

- **PySUS Contributors** - For making Brazilian health data accessible
- **WHO** - For maintaining the Global Health Observatory
- **All data providers** who make epidemiological data openly accessible
- **Global public health community**

## 📞 Contact

- **Author:** Flávio Codeço Coelho (@fccoelho)
- **Website:** https://fccoelho.github.io/
- **Documentation:** https://epidatasets.readthedocs.io

---

<p align="center">
  <b>Made with ❤️ for the epidemiological research community</b>
</p>

<p align="center">
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues/new?template=bug_report.yml">🐛 Report Bug</a> •
  <a href="https://github.com/fccoelho/epidemiological-datasets/issues/new?template=feature_request.yml">💡 Request Feature</a> •
  <a href="https://github.com/fccoelho/epidemiological-datasets/discussions">💬 Discussions</a>
</p>

---

**Disclaimer:** This repository is a community effort to catalog open data sources. Please always refer to the original data providers for official statistics and verify data usage terms. The maintainers are not responsible for data quality or availability.
