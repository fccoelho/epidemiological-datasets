"""Tests for the ECDC Surveillance Atlas accessor.

Network-free tests mock the unauthenticated ``AtlasService`` REST API with
the ``responses`` library, using response payloads captured from the live
API.  Live tests are gated behind ``@pytest.mark.external_api``.
"""

import json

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
from epidatasets.sources.epipulse import EpiPulseAccessor, EpiPulseAccessError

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


def _dt_widget(data_columns):
    """HTML page embedding a DataTables htmlwidget JSON blob."""
    blob = json.dumps(
        {
            "x": {
                "filter": "none",
                "vertical": False,
                "extensions": ["Buttons"],
                "data": data_columns,
            }
        }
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


@pytest.fixture
def atlas(tmp_path):
    return ECDCAtlasAccessor(cache_dir=tmp_path / "ecdc_atlas")


def mock_catalogue():
    """Register the three discovery endpoints."""
    responses.add(responses.GET, TOPICS_URL, json=TOPICS)
    responses.add(responses.GET, DATASETS_URL, json=WNF_DATASETS)
    responses.add(responses.GET, MEASURES_URL, json=WNF_ANNUAL_MEASURES)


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
        assert dict(zip(listing["season"], listing["available"])) == {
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
