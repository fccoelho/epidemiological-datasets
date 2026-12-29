"""Tests for the ECDC Surveillance Atlas accessor.

Network-free tests mock the unauthenticated ``AtlasService`` REST API with
the ``responses`` library, using response payloads captured from the live
API.  Live tests are gated behind ``@pytest.mark.external_api``.
"""

import json
import logging

import pandas as pd
import pytest
import requests
import responses

from epidatasets.sources.ecdc_atlas import (
    ATTRIBUTION,
    ECDCAtlasAccessor,
    ECDCAtlasDataError,
)
from epidatasets.sources.ecdc_opendata import ECDCOpenDataAccessor
from epidatasets.sources.epipulse import EpiPulseAccessError, EpiPulseAccessor

REST = ECDCAtlasAccessor.REST_BASE
TOPICS_URL = f"{REST}/GetHealthTopics"
DATASETS_URL = f"{REST}/GetDatasetsForHealthTopic"
MEASURES_URL = f"{REST}/GetIndicatorMeasuresForHealthTopicAndDataset"
RESULTS_URL = f"{REST}/GetMeasuresResults"
WNV_ARCHIVE = ECDCAtlasAccessor.WNV_MONTHLY_ARCHIVE
DENGUE_TRAVEL_BASE = ECDCAtlasAccessor.DENGUE_TRAVEL_BASE

# --- payload fixtures captured from the live API -----------------------

TOPICS = {
    "HealthTopics": [
        {"Code": "WNF", "Id": 60, "Label": "West Nile virus infection"},
        {"Code": "DENGUE", "Id": 16, "Label": "Dengue"},
        {"Code": "CHIK", "Id": 11, "Label": "Chikungunya virus disease"},
        {"Code": "ZIKA", "Id": 70, "Label": "Zika virus infection"},
        {"Code": "MEAS", "Id": 35, "Label": "Measles"},
        {"Code": "TBE", "Id": 56, "Label": "Tick-borne encephalitis"},
    ]
}

WNF_DATASETS = {
    "Datasets": [
        {"Code": "2025.EVD.YEARLY.PUBLIC.V1", "Id": 2113, "IsDefault": False},
        {"Code": "CURRENT.GENERAL", "Id": 27, "IsDefault": False},
        {"Code": "CURRENT.WNF.WEEKLY", "Id": 138, "IsDefault": False},
    ]
}

_ANNUAL_RESOLUTIONS = {
    "Resolutions": [
        {
            "GeoLevelLabel": "Country",
            "GeoLevelNumber": "1",
            "TimeUnitCode": "Y",
            "TimeUnitLabel": "Year",
        }
    ]
}

_WNF_WEEKLY_RESOLUTIONS = {
    "Resolutions": [
        {
            "GeoLevelLabel": "Subnational unit (NUTS3/GAUL1)",
            "GeoLevelNumber": "1",
            "TimeUnitCode": "W",
            "TimeUnitLabel": "Week",
        },
        {
            "GeoLevelLabel": "Country",
            "GeoLevelNumber": "2",
            "TimeUnitCode": "W",
            "TimeUnitLabel": "Week",
        },
    ]
}

WNF_ANNUAL_MEASURES = {
    "Measures": [
        {
            "Id": 1287784,
            "Label": "Reported cases",
            "Code": "AER.CASES",
            "Type": "I",
            "Unit": "N",
            "IsDefault": True,
            "ResolutionList": _ANNUAL_RESOLUTIONS,
        },
        {
            "Id": 1287783,
            "Label": "Notification rate",
            "Code": "AER.NOTRATE",
            "Type": "I",
            "Unit": "N/100000",
            "IsDefault": False,
            "ResolutionList": _ANNUAL_RESOLUTIONS,
        },
    ]
}

WNF_WEEKLY_MEASURES = {
    "Measures": [
        {
            "Id": 454981,
            "Label": "Human cases current time period",
            "Code": "ALL.COUNT",
            "Type": "I",
            "Unit": "N",
            "IsDefault": False,
            "ResolutionList": _WNF_WEEKLY_RESOLUTIONS,
        },
        {
            "Id": 454982,
            "Label": "Human cases",
            "Code": "ALL.CUMULATIVE.COUNT",
            "Type": "I",
            "Unit": "N",
            "IsDefault": True,
            "ResolutionList": _WNF_WEEKLY_RESOLUTIONS,
        },
    ]
}


def _result_row(**overrides):
    """A GetMeasuresResults row in the exact live-API shape."""
    row = {
        "GeoCountry": "FR",
        "GeoLabel": "France",
        "HealthTopicName": "Dengue",
        "MeasureId": 1287784,
        "MeasureLabel": "Reported cases",
        "MeasurePopulation": "All cases",
        "MeasureType": "I",
        "MeasureUnit": "N",
        "N": 4877,
        "NMissing": 0,
        "TimeCode": "2024",
        "UID": 0,
        "XLabel": None,
        "XValue": 1.0,
        "YLabel": None,
        "YValue": 4877.0,
        "dGeoMnemonic": "FR",
    }
    row.update(overrides)
    return row


DENGUE_ANNUAL_RESULTS = {
    "MeasureResults": [
        _result_row(),
        _result_row(
            GeoCountry="IT",
            GeoLabel="Italy",
            dGeoMnemonic="IT",
            N=741,
            YValue=741.0,
        ),
        _result_row(
            MeasurePopulation="Locally acquired cases",
            N=83,
            YValue=83.0,
        ),
        _result_row(
            GeoCountry="IT",
            GeoLabel="Italy",
            dGeoMnemonic="IT",
            MeasurePopulation="Locally acquired cases",
            N=238,
            YValue=238.0,
        ),
    ]
}

WNF_WEEKLY_RESULTS = {
    "MeasureResults": [
        {
            "GeoCountry": "IT",
            "GeoLabel": "Italy",
            "HealthTopicName": "West Nile virus infection",
            "MeasureId": 454981,
            "MeasureLabel": "Human cases current time period",
            "MeasurePopulation": "All cases",
            "MeasureType": "I",
            "MeasureUnit": "N",
            "N": 12,
            "NMissing": 0,
            "TimeCode": "2025-W30",
            "UID": 0,
            "XLabel": None,
            "XValue": 1.0,
            "YLabel": None,
            "YValue": 12.0,
            "dGeoMnemonic": "IT",
        },
        {
            "GeoCountry": "IT",
            "GeoLabel": "Italy",
            "HealthTopicName": "West Nile virus infection",
            "MeasureId": 454981,
            "MeasureLabel": "Human cases current time period",
            "MeasurePopulation": "All cases",
            "MeasureType": "I",
            "MeasureUnit": "N",
            "N": 9,
            "NMissing": 0,
            "TimeCode": "2025-W31",
            "UID": 0,
            "XLabel": None,
            "XValue": 1.0,
            "YLabel": None,
            "YValue": 9.0,
            "dGeoMnemonic": "IT",
        },
    ]
}


def _dt_widget(data_columns, ensure_ascii=True):
    """HTML page embedding a DataTables htmlwidget JSON blob."""
    blob = json.dumps(
        {
            "x": {
                "filter": "none",
                "vertical": False,
                "extensions": ["Buttons"],
                "data": data_columns,
            }
        },
        ensure_ascii=ensure_ascii,
    )
    return (
        "<html><body>"
        f'<script type="application/json" data-for="htmlwidget-abc">{blob}'
        "</script></body></html>"
    )


def _wnf_report_html():
    """Minimal WNF season report with the embedded NUTS3 table."""
    columns = [
        ["EU/EEA countries", "EU/EEA countries", "EU neighbouring countries"],
        ["Italy", "Greece", "Serbia"],
        ["Lazio", "Central Greece", "Beograd"],
        ["ITI44", "EL62", "RS11"],
        [267, 40, 55],
    ]
    return _dt_widget(columns)


DENGUE_TRAVEL_CSV = (
    "countryName,NumberOfCases,ClopperPearsonLower,InfectionRate,ClopperPearsonUpper\n"
    "Dominica,10,764.95,1589.83,2904.26\n"
    '"Martinique, France",1058,171.02,181.08,190.20\n'
)

# --- payloads pinning ``value`` and the row selection -------------------
# Captured from the live API (2026-12-23). In a ``MeasureResults`` row ``N``
# is the number of records behind the cell — the same for every measure of
# that cell — and ``YValue`` is the measure's own value.

AMR_TOPICS = {
    "HealthTopics": [{"Code": "AMR", "Id": 4, "Label": "Antimicrobial resistance"}]
}
MEAS_TOPICS = {"HealthTopics": [{"Code": "MEAS", "Id": 35, "Label": "Measles"}]}

_AMR_POP = "Acinetobacter spp.|Aminoglycosides"

AMR_MEASURES = {
    "Measures": [
        {
            "Id": 1251516,
            "Label": "Total tested isolates",
            "Code": "ACISPP.AMINOGLYCOSIDES.COUNT",
            "Type": "I",
            "Unit": "N",
            "IsDefault": False,
            "ResolutionList": _ANNUAL_RESOLUTIONS,
        },
        {
            "Id": 1251515,
            "Label": "R - resistant isolates",
            "Code": "ACISPP.AMINOGLYCOSIDES.R.COUNT",
            "Type": "I",
            "Unit": "N",
            "IsDefault": False,
            "ResolutionList": _ANNUAL_RESOLUTIONS,
        },
        {
            "Id": 1251517,
            "Label": "R - resistant isolates, percentage  ",
            "Code": "ACISPP.AMINOGLYCOSIDES.R.PROPORTION",
            "Type": "I",
            "Unit": "%",
            "IsDefault": True,
            "ResolutionList": _ANNUAL_RESOLUTIONS,
        },
    ]
}


def _amr_row(country, label, measure_id, unit, n, yvalue):
    return _result_row(
        GeoCountry=country,
        GeoLabel=country,
        dGeoMnemonic=country,
        HealthTopicName="Antimicrobial resistance",
        MeasureId=measure_id,
        MeasureLabel=label,
        MeasurePopulation=_AMR_POP,
        MeasureUnit=unit,
        TimeCode="2023",
        N=n,
        YValue=yvalue,
    )


AMR_2023_RESULTS = {
    "MeasureResults": [
        # Austria: 71 tested isolates, 6 of them resistant -> 8.45 %
        _amr_row("AT", "Total tested isolates", 1251516, "N", 71, 71.0),
        _amr_row("AT", "R - resistant isolates", 1251515, "N", 71, 6.0),
        _amr_row(
            "AT", "R - resistant isolates, percentage  ", 1251517, "%", 71, 8.450704
        ),
        # Belgium: 149 tested isolates, 7 of them resistant -> 4.70 %
        _amr_row("BE", "Total tested isolates", 1251516, "N", 149, 149.0),
        _amr_row("BE", "R - resistant isolates", 1251515, "N", 149, 7.0),
        _amr_row(
            "BE", "R - resistant isolates, percentage  ", 1251517, "%", 149, 4.697987
        ),
        # Iceland: a single tested isolate — ECDC does not calculate the percentage
        _amr_row("IS", "R - resistant isolates, percentage  ", 1251517, "%", 1, None),
    ]
}


def _meas(measure_id, label, code, unit, is_default=False):
    return {
        "Id": measure_id,
        "Label": label,
        "Code": code,
        "Type": "I",
        "Unit": unit,
        "IsDefault": is_default,
        "ResolutionList": _ANNUAL_RESOLUTIONS,
    }


MEAS_MEASURES = {
    "Measures": [
        _meas(1264149, "Reported cases", "ALL.COUNT", "N", True),
        _meas(1264150, "Notification rate ", "ALL.RATE", "N/1000000"),
        _meas(1264146, "Notification rate", "ALL.LAST12MONTHS.RATE", "N/1000000"),
        _meas(1264153, "Number of deaths", "ALL.FATAL.COUNT", "N"),
        _meas(
            1264154,
            "Vaccination coverage first dose",
            "ALL.VACCCOVERAGE1DOSE.PROPORTION",
            "%",
        ),
    ]
}


def _meas_row(measure_id, label, n, yvalue, unit="N"):
    return _result_row(
        GeoCountry="AT",
        GeoLabel="Austria",
        dGeoMnemonic="AT",
        HealthTopicName="Measles",
        MeasureId=measure_id,
        MeasureLabel=label,
        MeasureUnit=unit,
        TimeCode="2024",
        N=n,
        YValue=yvalue,
    )


MEAS_AT_2024_RESULTS = {
    "MeasureResults": [
        # Austria 2024: 542 reported cases, 59.18 per million, no deaths
        _meas_row(1264149, "Reported cases", 542, 542.0),
        _meas_row(1264150, "Notification rate ", 542, 59.178381, "N/1000000"),
        _meas_row(1264153, "Number of deaths", 542, 0.0),
        _meas_row(1264154, "Vaccination coverage first dose", 0, 90.0, "%"),
    ]
}

MEAS_MIXED_GRANULARITY_RESULTS = {
    "MeasureResults": [
        # the annual row plus two of the monthly rows the API returns when
        # ``timeCodes`` is empty (monthly values illustrative)
        _meas_row(1264149, "Reported cases", 542, 542.0),
        _result_row(
            GeoCountry="AT",
            GeoLabel="Austria",
            dGeoMnemonic="AT",
            HealthTopicName="Measles",
            MeasureId=1264149,
            MeasureLabel="Reported cases",
            TimeCode="2024-01",
            N=100,
            YValue=100.0,
        ),
        _result_row(
            GeoCountry="AT",
            GeoLabel="Austria",
            dGeoMnemonic="AT",
            HealthTopicName="Measles",
            MeasureId=1264149,
            MeasureLabel="Reported cases",
            TimeCode="2024-02",
            N=442,
            YValue=442.0,
        ),
    ]
}

WNF_MIXED_GRANULARITY_RESULTS = {
    "MeasureResults": WNF_WEEKLY_RESULTS["MeasureResults"]
    + [
        # annual-code row inside the weekly dataset (value illustrative)
        {
            "GeoCountry": "IT",
            "GeoLabel": "Italy",
            "HealthTopicName": "West Nile virus infection",
            "MeasureId": 454981,
            "MeasureLabel": "Human cases current time period",
            "MeasurePopulation": "All cases",
            "MeasureType": "I",
            "MeasureUnit": "N",
            "N": 300,
            "NMissing": 0,
            "TimeCode": "2025",
            "UID": 0,
            "XLabel": None,
            "XValue": 1.0,
            "YLabel": None,
            "YValue": 300.0,
            "dGeoMnemonic": "IT",
        }
    ]
}

DENGUE_SPLIT_RESULTS = {
    "MeasureResults": [
        # France 2024: 4,877 cases = 83 locally acquired + 4,794 travel-associated
        _result_row(),
        _result_row(MeasurePopulation="Locally acquired cases", N=83, YValue=83.0),
        _result_row(
            MeasurePopulation="Travel-associated cases", N=4877, YValue=4794.0
        ),
        # two of the départements behind the 83 locally acquired cases
        _result_row(
            dGeoMnemonic="FRL03",
            GeoLabel="Alpes-Maritimes",
            MeasurePopulation="Locally acquired cases",
            N=17,
            YValue=17.0,
        ),
        _result_row(
            dGeoMnemonic="FRL05",
            GeoLabel="Var",
            MeasurePopulation="Locally acquired cases",
            N=41,
            YValue=41.0,
        ),
        # supra-national aggregate: no GeoCountry
        _result_row(
            GeoCountry=None,
            dGeoMnemonic="EUEEA30_21",
            GeoLabel="EU/EEA (without UK)",
            N=10178,
            YValue=10178.0,
        ),
    ]
}


@pytest.fixture
def atlas(tmp_path):
    return ECDCAtlasAccessor(cache_dir=tmp_path / "ecdc_atlas")


def mock_catalogue():
    """Register the three discovery endpoints."""
    responses.add(responses.GET, TOPICS_URL, json=TOPICS)
    responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
    responses.add(responses.GET, MEASURES_URL, json=WNF_ANNUAL_MEASURES)


def mock_discovery(topics, measures, datasets=WNF_DATASETS):
    """Register the three discovery endpoints with the given payloads."""
    responses.add(responses.GET, TOPICS_URL, json=topics)
    responses.add(responses.GET, DATASETS_URL, json=datasets)
    responses.add(responses.GET, MEASURES_URL, json=measures)


# ======================================================================
# Catalogue
# ======================================================================


class TestCatalogue:
    @responses.activate
    def test_list_health_topics(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        topics = atlas.list_health_topics()
        assert {"disease_code", "health_topic_id", "disease", "category"} <= set(
            topics.columns
        )
        assert "WNF" in topics["disease_code"].values
        wnf = topics[topics["disease_code"] == "WNF"].iloc[0]
        assert wnf["health_topic_id"] == 60
        assert wnf["category"] == "vector_borne"

    @responses.activate
    def test_list_health_topics_falls_back_to_static(self, atlas):
        # No reachable API: the static verified catalogue must be used.
        responses.add(
            responses.GET,
            TOPICS_URL,
            body=requests.exceptions.ConnectionError("offline"),
        )
        topics = atlas.list_health_topics()
        assert len(topics) >= 78
        assert "DENGUE" in topics["disease_code"].values

    def test_list_countries(self, atlas):
        countries = atlas.list_countries()
        assert len(countries) >= 37
        assert "DE" in countries["country_code"].values
        assert {"country_code", "country_name", "group"} == set(countries.columns)

    @responses.activate
    def test_list_arboviruses(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        arbo = atlas.list_arboviruses()
        assert set(arbo["disease_code"]) >= {"WNF", "DENGUE", "CHIK", "ZIKA", "TBE"}

    @responses.activate
    def test_get_available_diseases_alias(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        assert len(atlas.get_available_diseases()) == len(atlas.list_health_topics())

    @responses.activate
    def test_disease_categories(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        cats = atlas.get_disease_categories()
        assert "vector_borne" in cats["category"].values

    @responses.activate
    def test_resolve_topic_aliases(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        assert atlas._resolve_topic("West Nile virus")["disease_code"] == "WNF"
        assert atlas._resolve_topic("dengue")["disease_code"] == "DENGUE"
        assert atlas._resolve_topic("Zika")["disease_code"] == "ZIKA"
        with pytest.raises(ValueError, match="Unknown disease"):
            atlas._resolve_topic("Atlantis fever")


# ======================================================================
# Datasets and measures discovery
# ======================================================================


class TestDiscovery:
    @responses.activate
    def test_list_datasets(self, atlas):
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        datasets = atlas.list_datasets("WNF")
        codes = set(datasets["dataset_code"])
        assert {"CURRENT.GENERAL", "CURRENT.WNF.WEEKLY"} <= codes
        row = datasets[datasets["dataset_code"] == "CURRENT.GENERAL"].iloc[0]
        assert row["dataset_id"] == 27

    @responses.activate
    def test_list_measures(self, atlas):
        mock_catalogue()
        measures = atlas.list_measures("WNF")
        labels = set(measures["measure"])
        assert "Reported cases" in labels
        assert measures.iloc[0]["resolutions"][0]["time_unit_code"] == "Y"

    @responses.activate
    def test_weekly_dataset_resolution(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        topic = atlas._resolve_topic("WNF")
        ds = atlas._resolve_dataset(topic, None, temporal="weekly")
        assert ds["dataset_code"] == "CURRENT.WNF.WEEKLY"

    @responses.activate
    def test_annual_dataset_resolution_prefers_current_general(self, atlas):
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        topic = {"disease_code": "WNF", "health_topic_id": 60, "disease": "x"}
        ds = atlas._resolve_dataset(topic, None, temporal="annual")
        assert ds["dataset_code"] == "CURRENT.GENERAL"

    @responses.activate
    def test_unknown_dataset_raises(self, atlas):
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        topic = {"disease_code": "WNF", "health_topic_id": 60, "disease": "x"}
        with pytest.raises(ValueError, match="not available"):
            atlas._resolve_dataset(topic, "NOT_A_DATASET")

    @responses.activate
    def test_weekly_dataset_missing_raises(self, atlas):
        responses.add(
            responses.GET,
            DATASETS_URL,
            json={
                "Datasets": [{"Code": "CURRENT.GENERAL", "Id": 27, "IsDefault": False}]
            },
        )
        topic = {"disease_code": "MEAS", "health_topic_id": 35, "disease": "x"}
        with pytest.raises(ValueError, match="No weekly dataset"):
            atlas._resolve_dataset(topic, None, temporal="weekly")


# ======================================================================
# Data queries (GetMeasuresResults)
# ======================================================================


class TestGetDiseaseData:
    @responses.activate
    def test_annual_cases(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        df = atlas.get_disease_data("Dengue", years=[2024])
        assert not df.empty
        assert (df["health_topic_code"] == "DENGUE").all()
        assert set(df["country_code"]) == {"FR", "IT"}
        assert df["value"].dtype.kind in "if"
        fr_cases = df[
            (df["country_code"] == "FR") & (df["measure_population"] == "All cases")
        ]["value"].iloc[0]
        assert fr_cases == 4877
        assert df.attrs["attribution"] == ATTRIBUTION

    @responses.activate
    def test_population_filter(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        df = atlas.get_disease_data(
            "Dengue", years=[2024], population="Locally acquired cases"
        )
        assert (df["measure_population"] == "Locally acquired cases").all()
        assert set(df["value"]) == {83, 238}

    @responses.activate
    def test_single_country_string(self, atlas):
        mock_catalogue()
        responses.add(
            responses.GET,
            RESULTS_URL,
            json={"MeasureResults": [_result_row()]},
        )
        df = atlas.get_disease_data("Dengue", countries="IT", years=[2024])
        assert not df.empty

    @responses.activate
    def test_country_names_accepted(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        df = atlas.get_disease_data(
            "Dengue", countries=["France", "Italy"], years=[2024]
        )
        assert not df.empty

    @responses.activate
    def test_unknown_country_raises(self, atlas):
        mock_catalogue()
        with pytest.raises(ValueError, match="Unknown country"):
            atlas.get_disease_data("Dengue", countries=["Atlantis"], years=[2024])

    @responses.activate
    def test_weekly_temporal_resolves_nuts3_and_country_levels(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        responses.add(responses.GET, MEASURES_URL, json=WNF_WEEKLY_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json=WNF_WEEKLY_RESULTS)
        df = atlas.get_disease_data(
            "WNF",
            temporal="weekly",
            admin_level="country",
            weeks=["2025-W30", "2025-W31"],
        )
        assert list(df["time_code"]) == ["2025-W30", "2025-W31"]
        assert df["value"].sum() == 21

    @responses.activate
    def test_weekly_admin_level_uses_subnational(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        responses.add(responses.GET, MEASURES_URL, json=WNF_WEEKLY_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json={"MeasureResults": []})
        atlas.get_disease_data(
            "WNF", temporal="weekly", admin_level="nuts3", weeks=["2025-W30"]
        )
        params = responses.calls[-1].request.url
        assert "geoLevel=1" in params  # NUTS3 for the weekly WNF dataset

    @responses.activate
    def test_http_error_wrapped(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        responses.add(responses.GET, MEASURES_URL, json=WNF_ANNUAL_MEASURES)
        responses.add(responses.GET, RESULTS_URL, body="boom", status=500)
        with pytest.raises(ECDCAtlasDataError, match="request failed"):
            atlas.get_disease_data("Dengue", years=[2024])

    @responses.activate
    def test_disk_caching_avoids_repeat_http(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        df1 = atlas.get_disease_data("Dengue", years=[2024])
        df2 = atlas.get_disease_data("Dengue", years=[2024])
        assert len(df1) == len(df2)
        # results endpoint only called once (second hit served from cache)
        assert len(responses.calls) == 4

    @responses.activate
    def test_invalid_json_falls_back_to_static(self, atlas):
        responses.add(responses.GET, TOPICS_URL, body="not json", status=200)
        # garbage from the API degrades gracefully to the static catalogue
        topics = atlas.list_health_topics(use_cache=False)
        assert len(topics) >= 78
        assert "WNF" in topics["disease_code"].values

    @responses.activate
    def test_summary_statistics(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        summary = atlas.get_summary_statistics("Dengue", years=[2024])
        assert {"country_code", "time_code", "total_cases"} <= set(summary.columns)


# ======================================================================
# ``value`` is the measure's value (``YValue``), not the record count (``N``)
# ======================================================================


class TestValueIsTheMeasureValue:
    """``N`` is the cell's record count, identical for every measure of the
    cell; it equals ``YValue`` only for the base count measure, which is all
    the original live smoke tests (reported cases) could see."""

    @responses.activate
    def test_amr_measures_report_their_own_value(self, atlas):
        mock_discovery(AMR_TOPICS, AMR_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json=AMR_2023_RESULTS)

        # default measure: percentage of resistant isolates
        pct = atlas.get_disease_data("AMR", years=[2023]).set_index("country_code")
        assert set(pct["measure"]) == {"R - resistant isolates, percentage"}
        assert pct["value"].dropna().to_dict() == {"AT": 8.450704, "BE": 4.697987}
        assert pct["n"].to_dict() == {"AT": 71, "BE": 149, "IS": 1}
        # not calculated from a single isolate — the record count is still there
        assert pd.isna(pct.loc["IS", "value"])

        resistant = atlas.get_disease_data(
            "AMR", years=[2023], measure="R - resistant isolates"
        )
        assert dict(
            zip(resistant["country_code"], resistant["value"], strict=True)
        ) == {
            "AT": 6.0,
            "BE": 7.0,
        }

        tested = atlas.get_disease_data(
            "AMR", years=[2023], measure="Total tested isolates"
        )
        assert (tested["value"] == tested["n"]).all()

    @responses.activate
    def test_deaths_rates_and_coverage_are_not_the_case_count(self, atlas):
        mock_discovery(MEAS_TOPICS, MEAS_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json=MEAS_AT_2024_RESULTS)

        deaths = atlas.get_disease_data(
            "Measles", years=[2024], measure="Number of deaths"
        )
        assert deaths["value"].tolist() == [0.0]
        assert deaths["n"].tolist() == [542.0]

        rate = atlas.get_disease_data(
            "Measles", years=[2024], measure="notification_rate"
        )
        assert rate["value"].tolist() == [59.178381]
        assert rate["n"].tolist() == [542.0]

        coverage = atlas.get_disease_data(
            "Measles", years=[2024], measure="Vaccination coverage first dose"
        )
        assert coverage["value"].tolist() == [90.0]
        assert coverage["n"].tolist() == [0.0]

    @responses.activate
    def test_population_split_reports_the_split_value(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_SPLIT_RESULTS)

        travel = atlas.get_disease_data(
            "Dengue", years=[2024], population="Travel-associated cases"
        )

        assert travel["value"].tolist() == [4794.0]
        assert travel["n"].tolist() == [4877.0]


# ======================================================================
# Row selection: ``temporal`` and ``admin_level`` are honoured row by row
# ======================================================================


class TestRowSelection:
    @responses.activate
    def test_unfiltered_years_return_only_annual_rows(self, atlas):
        mock_catalogue()
        responses.add(
            responses.GET, RESULTS_URL, json=MEAS_MIXED_GRANULARITY_RESULTS
        )

        df = atlas.get_disease_data("Measles")  # years=None -> empty timeCodes

        assert df["time_code"].tolist() == ["2024"]
        assert df["value"].tolist() == [542.0]

    @responses.activate
    def test_weekly_keeps_only_weekly_codes(self, atlas):
        responses.add(responses.GET, TOPICS_URL, json=TOPICS)
        responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
        responses.add(responses.GET, MEASURES_URL, json=WNF_WEEKLY_MEASURES)
        responses.add(
            responses.GET, RESULTS_URL, json=WNF_MIXED_GRANULARITY_RESULTS
        )

        df = atlas.get_disease_data("WNF", temporal="weekly")

        assert list(df["time_code"]) == ["2025-W30", "2025-W31"]
        assert df["value"].sum() == 21

    @responses.activate
    def test_unrecognised_time_codes_raise(self, atlas):
        mock_catalogue()
        responses.add(
            responses.GET,
            RESULTS_URL,
            json={"MeasureResults": [_result_row(TimeCode="2023/2024")]},
        )

        with pytest.raises(ECDCAtlasDataError, match="no annual time codes"):
            atlas.get_disease_data("Dengue")

    @responses.activate
    def test_country_level_drops_nested_subnational_rows(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_SPLIT_RESULTS)

        df = atlas.get_disease_data("Dengue", years=[2024])

        local = df[df["measure_population"] == "Locally acquired cases"]
        assert local["region_code"].tolist() == ["FR"]
        assert local["value"].tolist() == [83.0]
        # supra-national aggregates (no country_code) are kept
        assert df["country_code"].isna().sum() == 1

    @responses.activate
    def test_summary_does_not_double_count_subnational_rows(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_SPLIT_RESULTS)

        summary = atlas.get_summary_statistics(
            "Dengue", years=[2024], population="Locally acquired cases"
        )

        fr = summary.loc[summary["country_code"] == "FR", "total_cases"]
        assert fr.tolist() == [83]

    @responses.activate
    def test_nuts3_keeps_only_subnational_rows(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_SPLIT_RESULTS)

        df = atlas.get_disease_data("Dengue", years=[2024], admin_level="nuts3")

        assert sorted(df["region_code"]) == ["FRL03", "FRL05"]
        assert (df["country_code"] == "FR").all()

    @responses.activate
    def test_nuts3_without_subnational_data_raises(self, atlas):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)

        with pytest.raises(ValueError, match="No subnational"):
            atlas.get_disease_data("Dengue", years=[2024], admin_level="nuts3")


# ======================================================================
# Measure labels: stray whitespace, duplicates told apart by ``code``
# ======================================================================


class TestMeasureLabelMatching:
    @responses.activate
    def test_labels_are_stripped_and_duplicates_differ_by_code(self, atlas):
        mock_discovery(MEAS_TOPICS, MEAS_MEASURES)

        measures = atlas.list_measures("Measles")

        assert (measures["measure"] == measures["measure"].str.strip()).all()
        rates = measures.loc[measures["measure"] == "Notification rate", "code"]
        assert set(rates) == {"ALL.RATE", "ALL.LAST12MONTHS.RATE"}

    @responses.activate
    def test_alias_resolves_to_the_measure_that_carries_data(self, atlas):
        mock_discovery(MEAS_TOPICS, MEAS_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json=MEAS_AT_2024_RESULTS)

        df = atlas.get_disease_data(
            "Measles", years=[2024], measure="notification_rate"
        )

        assert df["measure_code"].tolist() == ["ALL.RATE"]
        assert df["value"].tolist() == [59.178381]


class TestMeasureFallbackIsFlagged:
    """A requested label that matches nothing is replaced by the default
    measure; that substitution must be visible to the caller (``df.attrs``),
    never only a log line — otherwise a query for deaths reads as cases."""

    @responses.activate
    def test_unknown_label_flags_the_substituted_default(self, atlas, caplog):
        mock_discovery(MEAS_TOPICS, MEAS_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json=MEAS_AT_2024_RESULTS)

        with caplog.at_level(logging.WARNING, logger="epidatasets.sources.ecdc_atlas"):
            df = atlas.get_disease_data(
                "Measles", years=[2024], measure="Hospital admissions"
            )

        assert df.attrs["measure_fallback"] == "Hospital admissions"
        assert set(df["measure"]) == {"Reported cases"}
        assert "Hospital admissions" in caplog.text

    @responses.activate
    def test_matched_label_and_implicit_default_are_not_flagged(self, atlas):
        mock_discovery(MEAS_TOPICS, MEAS_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json=MEAS_AT_2024_RESULTS)
        responses.add(responses.GET, RESULTS_URL, json=MEAS_AT_2024_RESULTS)

        by_label = atlas.get_disease_data("Measles", years=[2024], measure="deaths")
        by_default = atlas.get_disease_data("Measles", years=[2024], measure=None)

        assert "measure_fallback" not in by_label.attrs
        assert set(by_label["measure"]) == {"Number of deaths"}
        assert "measure_fallback" not in by_default.attrs
        assert set(by_default["measure"]) == {"Reported cases"}

    @responses.activate
    def test_measure_id_is_never_a_substitution(self, atlas):
        mock_discovery(MEAS_TOPICS, MEAS_MEASURES)
        responses.add(responses.GET, RESULTS_URL, json=MEAS_AT_2024_RESULTS)

        df = atlas.get_disease_data("Measles", years=[2024], measure=1264153)

        assert "measure_fallback" not in df.attrs
        assert set(df["measure"]) == {"Number of deaths"}


# ======================================================================
# WNF monthly-report season tables
# ======================================================================


class TestWNFSeasonReports:
    @responses.activate
    def test_get_wnf_season_report(self, atlas):
        responses.add(
            responses.GET, f"{WNV_ARCHIVE}/wnv-2025.html", body=_wnf_report_html()
        )
        df = atlas.get_wnf_season_report(2025)
        assert list(df.columns) == [
            "season",
            "region_group",
            "country",
            "region_name",
            "region_code",
            "cases",
        ]
        assert len(df) == 3
        assert df["cases"].sum() == 267 + 40 + 55
        # sorted by country (alphabetical), then cases descending
        greece = df[df["country"] == "Greece"].iloc[0]
        assert greece["region_code"] == "EL62" and greece["cases"] == 40
        italy = df[df["country"] == "Italy"].iloc[0]
        assert italy["region_code"] == "ITI44" and italy["cases"] == 267
        assert df.attrs["source"].startswith("ECDC West Nile virus monthly report")

    @responses.activate
    def test_season_report_404_wrapped(self, atlas):
        responses.add(responses.GET, f"{WNV_ARCHIVE}/wnv-1999.html", status=404)
        with pytest.raises(ECDCAtlasDataError, match="Could not download"):
            atlas.get_wnf_season_report(1999)

    def test_no_table_in_html_raises(self, atlas):
        with pytest.raises(ECDCAtlasDataError, match="Could not locate"):
            atlas._extract_datatable("<html><body>empty</body></html>", "x")

    @responses.activate
    def test_list_wnf_season_reports(self, atlas):
        responses.add(responses.HEAD, f"{WNV_ARCHIVE}/wnv-2024.html", status=200)
        responses.add(responses.HEAD, f"{WNV_ARCHIVE}/wnv-2025.html", status=404)
        listing = atlas.list_wnf_season_reports(first_year=2024, last_year=2025)
        assert dict(zip(listing["season"], listing["available"], strict=False)) == {
            2024: True,
            2025: False,
        }


# ======================================================================
# Travel-associated dengue CSVs
# ======================================================================


class TestDengueTravel:
    @responses.activate
    def test_get_dengue_travel_cases_all(self, atlas):
        responses.add(
            responses.GET,
            f"{DENGUE_TRAVEL_BASE}/travel_associated_dengue_cases_2024.csv",
            body=DENGUE_TRAVEL_CSV,
        )
        responses.add(
            responses.GET,
            f"{DENGUE_TRAVEL_BASE}/travel_associated_dengue_cases_2020-2024.csv",
            body=DENGUE_TRAVEL_CSV,
        )
        df = atlas.get_dengue_travel_cases(period="all")
        assert set(df["period"]) == {"current", "five_year"}
        assert {"place_of_infection", "cases", "rate_per_100k_travellers"} <= set(
            df.columns
        )
        assert df["cases"].sum() == 2 * (10 + 1058)

    @responses.activate
    def test_current_only(self, atlas):
        responses.add(
            responses.GET,
            f"{DENGUE_TRAVEL_BASE}/travel_associated_dengue_cases_2024.csv",
            body=DENGUE_TRAVEL_CSV,
        )
        df = atlas.get_dengue_travel_cases(period="current")
        assert (df["period"] == "current").all()

    def test_invalid_period_raises(self, atlas):
        with pytest.raises(ValueError, match="period"):
            atlas.get_dengue_travel_cases(period="decade")

    @responses.activate
    def test_download_error_wrapped(self, atlas):
        responses.add(
            responses.GET,
            f"{DENGUE_TRAVEL_BASE}/travel_associated_dengue_cases_2024.csv",
            status=404,
        )
        with pytest.raises(ECDCAtlasDataError, match="Could not download"):
            atlas.get_dengue_travel_cases(period="current")


# ======================================================================
# Encoding of the two scraped sources (UTF-8, no charset in the header)
# ======================================================================


class TestSourceEncoding:
    @responses.activate
    def test_wnf_report_keeps_utf8_region_names(self, atlas):
        page = _dt_widget(
            [["EU neighbouring countries"], ["Albania"], ["Lezhë"], ["AL014"], [1]],
            ensure_ascii=False,
        ).encode("utf-8")
        responses.add(
            responses.GET,
            f"{WNV_ARCHIVE}/wnv-2025.html",
            body=page,
            content_type="text/html",
        )

        df = atlas.get_wnf_season_report(2025)

        assert df["region_name"].tolist() == ["Lezhë"]

    @responses.activate
    def test_bom_does_not_leak_into_the_first_column_name(self, atlas):
        responses.add(
            responses.GET,
            f"{DENGUE_TRAVEL_BASE}/travel_associated_dengue_cases_2024.csv",
            body=b"\xef\xbb\xbf" + DENGUE_TRAVEL_CSV.encode("utf-8"),
            content_type="text/csv",
        )

        df = atlas.get_dengue_travel_cases(period="current")

        assert "place_of_infection" in df.columns
        assert df["place_of_infection"].iloc[0] == "Dominica"


# ======================================================================
# Deprecated ECDC OpenData wrapper
# ======================================================================


class TestECDCOpenDataWrapper:
    def test_get_available_diseases_offline(self, tmp_path):
        accessor = ECDCOpenDataAccessor(cache_dir=tmp_path)
        with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
            rsps.add(
                responses.GET,
                TOPICS_URL,
                body=requests.exceptions.ConnectionError("offline"),
            )
            diseases = accessor.get_available_diseases()
        assert isinstance(diseases, pd.DataFrame)
        assert len(diseases) > 0

    @responses.activate
    def test_get_disease_data_delegates_with_warning(self, tmp_path):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        accessor = ECDCOpenDataAccessor(cache_dir=tmp_path)
        with pytest.warns(DeprecationWarning):
            df = accessor.get_disease_data("Dengue", country="FR", years=[2024])
        assert not df.empty

    @responses.activate
    def test_convenience_function(self, tmp_path):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        from epidatasets.sources.ecdc_opendata import get_ecdc_disease_data

        with pytest.warns(DeprecationWarning):
            df = get_ecdc_disease_data("Dengue", years=[2024])
        assert not df.empty


# ======================================================================
# EpiPulse (Atlas-backed aggregates, honest errors)
# ======================================================================


class TestEpiPulse:
    def test_catalogue_includes_arboviruses(self):
        accessor = EpiPulseAccessor()
        diseases = accessor.get_available_diseases()
        assert {"West Nile", "Dengue", "Chikungunya", "Zika"} <= set(
            diseases["disease"]
        )

    def test_get_available_countries(self):
        accessor = EpiPulseAccessor()
        countries = accessor.get_available_countries()
        assert len(countries) == 30

    @responses.activate
    def test_get_cases_delegates_to_atlas(self, tmp_path):
        mock_catalogue()
        responses.add(responses.GET, RESULTS_URL, json=DENGUE_ANNUAL_RESULTS)
        accessor = EpiPulseAccessor(cache_dir=tmp_path)
        df = accessor.get_cases("Dengue", year=2024)
        assert (df["health_topic_code"] == "DENGUE").all()

    def test_get_cases_unknown_disease_raises(self, tmp_path):
        accessor = EpiPulseAccessor(cache_dir=tmp_path)
        with pytest.raises(EpiPulseAccessError, match="no public aggregate"):
            accessor.get_cases("Mpox")

    def test_get_events_raises(self, tmp_path):
        with pytest.raises(EpiPulseAccessError, match="EpiPulse users"):
            EpiPulseAccessor(cache_dir=tmp_path).get_events()

    def test_get_line_list_raises(self, tmp_path):
        with pytest.raises(EpiPulseAccessError, match="data request"):
            EpiPulseAccessor(cache_dir=tmp_path).get_line_list("Dengue")

    def test_summary_is_static(self, tmp_path):
        summary = EpiPulseAccessor(cache_dir=tmp_path).get_surveillance_summary(
            year=2025
        )
        assert summary["year"] == 2025
        assert summary["total_countries"] == 30


# ======================================================================
# Live API smoke tests
# ======================================================================


@pytest.mark.external_api
class TestLiveAtlasAPI:
    """Verified against the live, unauthenticated ECDC Atlas API."""

    def setup_method(self):
        self.atlas = ECDCAtlasAccessor()

    def test_live_topics(self):
        topics = self.atlas.list_health_topics(use_cache=False)
        assert len(topics) >= 75
        assert "WNF" in topics["disease_code"].values

    def test_live_dengue_annual(self):
        df = self.atlas.get_disease_data("Dengue", years=[2024], population="All cases")
        assert not df.empty
        assert (df["measure"] == "Reported cases").all()
        # France reported thousands of dengue cases in 2024 (imported + local)
        fr = df[df["country_code"] == "FR"]["value"].iloc[0]
        assert fr > 1000

    def test_live_wnf_italy_2025(self):
        df = self.atlas.get_disease_data(
            "WNF", countries=["IT"], years=[2025], population="All cases"
        )
        assert not df.empty
        cases = df[df["measure"] == "Reported cases"]["value"].iloc[0]
        assert cases >= 700  # 2025 was Italy's largest WNF season on record

    def test_live_local_vs_travel_split(self):
        df = self.atlas.get_disease_data("Dengue", countries=["FR"], years=[2024])
        populations = set(df["measure_population"])
        assert {"All cases", "Locally acquired cases"} <= populations

    def test_live_wnf_season_report(self):
        df = self.atlas.get_wnf_season_report(2025)
        assert not df.empty
        assert df["cases"].sum() > 500

    def test_live_dengue_travel(self):
        df = self.atlas.get_dengue_travel_cases(period="current")
        assert not df.empty
        assert (df["cases"] >= 0).all()
        assert "place_of_infection" in df.columns

    def test_live_amr_percentage_is_a_percentage(self):
        pct = self.atlas.get_disease_data(
            "AMR", years=[2023], measure="R - resistant isolates, percentage"
        )
        assert not pct.empty
        # the record count behind these cells runs into the tens of thousands
        assert pct["value"].dropna().between(0, 100).all()

    def test_live_deaths_are_fewer_than_cases(self):
        df = self.atlas.get_disease_data(
            "Measles", years=[2024], measure="Number of deaths"
        )
        assert 0 < df["value"].sum() < df["n"].sum()

    def test_live_unfiltered_years_are_annual_only(self):
        df = self.atlas.get_disease_data("WNF")
        assert not df.empty
        assert df["time_code"].astype(str).str.fullmatch(r"\d{4}").all()

    def test_live_wnf_region_names_are_not_mojibake(self):
        df = self.atlas.get_wnf_season_report(2025)
        assert not df.empty
        assert not df["region_name"].str.contains("Ã").any()
