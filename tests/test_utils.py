"""Tests for utility modules."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from epidatasets.utils.cache import CacheManager
from epidatasets.utils.geo import standardize_country_code, to_geodataframe
from epidatasets.utils.io import merge_dataframes, save_to_multiple_formats
from epidatasets.utils.rate_limit import RateLimiter
from epidatasets.utils.validation import DataValidator, validate_year_range


class TestCacheManager:
    def test_set_and_get(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = CacheManager(cache_dir=tmpdir)
            cache.set("test_key", {"data": "test_value"})
            result = cache.get("test_key")
            assert result == {"data": "test_value"}

    def test_get_missing_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = CacheManager(cache_dir=tmpdir)
            assert cache.get("nonexistent_key") is None

    def test_clear(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = CacheManager(cache_dir=tmpdir)
            cache.set("key1", {"a": 1})
            cache.set("key2", {"b": 2})
            cache.clear()
            assert cache.get("key1") is None
            assert cache.get("key2") is None


class TestRateLimiter:
    def test_basic(self):
        limiter = RateLimiter(requests_per_second=10.0)
        limiter.wait_if_needed()
        assert limiter.last_request_time is not None


class TestGeoUtils:
    def test_iso2_to_iso3(self):
        assert standardize_country_code("br") == "BRA"
        assert standardize_country_code("BR") == "BRA"
        assert standardize_country_code("BRA") == "BRA"
        assert standardize_country_code("us") == "USA"

    def test_already_iso3(self):
        assert standardize_country_code("GBR") == "GBR"
        assert standardize_country_code("DEU") == "DEU"


class TestToGeoDataFrame:
    """to_geodataframe: points from lat/lon columns, bad rows reported."""

    @pytest.fixture
    def cases(self):
        return pd.DataFrame(
            {
                "city": ["Rio de Janeiro", "Manaus", "Unknown", "Typo", "Text"],
                "latitude": [-22.9068, -3.119, None, 95.0, "-15.79"],
                "longitude": [-43.1729, -60.0217, -47.9, -47.9, "-47.88"],
                "cases": [120, 45, 3, 7, 10],
            },
            index=[10, 11, 12, 13, 14],
        )

    def test_points_land_where_expected(self, cases):
        pytest.importorskip("geopandas")
        with pytest.warns(UserWarning, match="2 of 5 row"):
            gdf = to_geodataframe(cases)
        assert list(gdf["city"]) == ["Rio de Janeiro", "Manaus", "Text"]
        rio = gdf.geometry.loc[10]
        # x is longitude and y is latitude, not the other way round.
        assert (rio.x, rio.y) == (-43.1729, -22.9068)
        assert gdf.geometry.loc[14].y == pytest.approx(-15.79)

    def test_crs_index_and_columns_kept(self, cases):
        pytest.importorskip("geopandas")
        with pytest.warns(UserWarning):
            gdf = to_geodataframe(cases)
        assert gdf.crs.to_epsg() == 4326
        assert list(gdf.index) == [10, 11, 14]
        assert {"city", "latitude", "longitude", "cases", "geometry"} <= set(gdf.columns)

    def test_input_not_modified(self, cases):
        pytest.importorskip("geopandas")
        before = cases.copy()
        with pytest.warns(UserWarning):
            to_geodataframe(cases)
        pd.testing.assert_frame_equal(cases, before)

    def test_all_valid_gives_no_warning(self, cases):
        pytest.importorskip("geopandas")
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            gdf = to_geodataframe(cases.iloc[:2])
        assert len(gdf) == 2

    def test_boundaries_are_valid(self):
        pytest.importorskip("geopandas")
        edges = pd.DataFrame({"latitude": [90, -90, 0], "longitude": [180, -180, 0]})
        assert len(to_geodataframe(edges)) == 3

    def test_custom_column_names_and_crs(self):
        pytest.importorskip("geopandas")
        df = pd.DataFrame({"LAT": [-22.9], "LON": [-43.2]})
        gdf = to_geodataframe(df, lat_col="LAT", lon_col="LON", crs="EPSG:4674")
        assert gdf.crs.to_epsg() == 4674

    def test_drop_invalid_false_raises(self, cases):
        pytest.importorskip("geopandas")
        with pytest.raises(ValueError, match="2 of 5 row"):
            to_geodataframe(cases, drop_invalid=False)

    def test_missing_column(self, cases):
        pytest.importorskip("geopandas")
        with pytest.raises(KeyError, match="lat"):
            to_geodataframe(cases, lat_col="lat")

    def test_clear_message_without_geopandas(self, cases, monkeypatch):
        import builtins

        real_import = builtins.__import__

        def no_geopandas(name, *args, **kwargs):
            if name == "geopandas" or name.startswith("geopandas."):
                raise ImportError("No module named 'geopandas'")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", no_geopandas)
        with pytest.raises(ImportError, match=r"epidatasets\[geo\]"):
            to_geodataframe(cases)


class TestValidation:
    def test_valid_ranges(self):
        validate_year_range(2020, 2024)
        validate_year_range(2000, 2000)

    def test_invalid_start_after_end(self):
        with pytest.raises(ValueError):
            validate_year_range(2024, 2020)

    def test_invalid_too_early(self):
        with pytest.raises(ValueError):
            validate_year_range(1800, 2020)

    def test_data_validator_valid_frame(self):
        data = pd.DataFrame(
            {
                "id": [1, 2],
                "cases": [10, 20],
                "date": ["2024-01-01", "2024-01-02"],
            }
        )
        report = DataValidator().validate(
            data,
            required_columns=["id", "cases", "date"],
            column_types={"cases": int},
            ranges={"cases": (0, 100)},
            unique_columns=["id"],
            date_columns=["date"],
        )
        assert report.quality_score == 100.0
        assert report.is_valid

    def test_data_validator_reports_quality_issues(self):
        data = pd.DataFrame(
            {
                "id": [1, 1, 2],
                "cases": [10, -1, None],
                "date": ["2024-01-01", "not-a-date", "2024-01-03"],
            }
        )
        report = DataValidator().validate(
            data,
            required_columns=["id", "cases", "date"],
            column_types={"cases": int},
            ranges={"cases": (0, 100)},
            unique_columns=["id"],
            date_columns=["date"],
        )
        assert report.quality_score < 100
        assert report.warnings
        assert report.errors
        assert report.suggested_cleaning
        assert report.checked_rows == 3

    def test_data_validator_reports_missing_columns(self):
        report = DataValidator().validate(
            pd.DataFrame({"value": [1]}), required_columns=["country"]
        )
        assert report.quality_score == 0.0
        assert "country" in report.errors[0]

    def test_data_validator_counts_each_missing_row_once(self):
        data = pd.DataFrame(
            {
                "a": [None, None, 3, 4, 5],
                "b": [None, 2, 3, 4, 5],
                "c": [None, None, 3, 4, 5],
            }
        )
        report = DataValidator().validate(data)
        assert report.failed_checks == 2
        assert report.total_checks == 5
        assert report.quality_score == 60.0
        assert "across 2 row(s)" in report.warnings[0]

    def test_data_validator_accepts_integral_float_values_for_int(self):
        data = pd.DataFrame({"cases": [10.0, 20.0, 30.0]})
        for expected_type in (int, "integer"):
            report = DataValidator().validate(data, column_types={"cases": expected_type})
            assert report.is_valid
            assert report.quality_score == 100.0

    def test_data_validator_rejects_non_integral_int_boundary(self):
        data = pd.DataFrame({"cases": [10.0, 20.5]})
        report = DataValidator().validate(data, column_types={"cases": int})
        assert report.quality_score < 100.0
        assert report.failed_checks == 1

    def test_data_validator_rejects_unknown_type_specification(self):
        with pytest.raises(ValueError, match="Unknown column type specification"):
            DataValidator().validate(
                pd.DataFrame({"cases": [1]}), column_types={"cases": "whole_number"}
            )

    def test_data_validator_handles_wide_frames_without_score_collapse(self):
        data = pd.DataFrame({f"column_{index}": [1, 2, 3, 4, 5] for index in range(20)})
        data.loc[0, "column_0"] = None
        report = DataValidator().validate(data)
        assert report.failed_checks == 1
        assert report.total_checks == 5
        assert report.quality_score == 80.0


class TestMergeDataframes:
    def test_merge_two(self):
        df1 = pd.DataFrame({"id": [1, 2], "a": [10, 20]})
        df2 = pd.DataFrame({"id": [1, 2], "b": [30, 40]})
        result = merge_dataframes([df1, df2], on=["id"])
        assert "a" in result.columns
        assert "b" in result.columns
        assert len(result) == 2

    def test_merge_empty(self):
        result = merge_dataframes([])
        assert result.empty

    def test_merge_single(self):
        df = pd.DataFrame({"a": [1, 2]})
        result = merge_dataframes([df])
        assert len(result) == 2


class TestSaveFormats:
    def test_csv_and_json(self):
        df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir) / "test_data"
            saved = save_to_multiple_formats(df, str(base_path), formats=["csv", "json"])
            assert "csv" in saved
            assert "json" in saved
            assert saved["csv"].exists()
            assert saved["json"].exists()
