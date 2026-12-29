"""Validation helpers for epidemiological data queries."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd


@dataclass
class ValidationReport:
    """Results returned by :class:`DataValidator`.

    ``quality_score`` is a percentage from 0 to 100.  Each active check gets
    one opportunity per row, and a failed row/check pair subtracts an equal
    share of the score.  The missing-value check fails each row containing one
    or more missing cells once.  Columns referenced by a rule that are absent
    count as structural failures and make the score zero.  With no rows or no
    checks, a report is considered valid and receives a score of 100.
    """

    quality_score: float
    warnings: list[str] = field(default_factory=list)
    suggested_cleaning: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    checked_rows: int = 0
    failed_checks: int = 0
    total_checks: int = 0

    @property
    def is_valid(self) -> bool:
        """Whether validation found no errors or warnings."""

        return not self.errors and not self.warnings


class DataValidator:
    """Run dependency-light quality checks on a pandas DataFrame."""

    def validate(
        self,
        data: pd.DataFrame,
        required_columns: Sequence[str] | None = None,
        column_types: Mapping[str, Any] | None = None,
        ranges: Mapping[str, tuple[Any, Any]] | None = None,
        unique_columns: Sequence[str] | None = None,
        date_columns: Sequence[str] | None = None,
    ) -> ValidationReport:
        """Validate common structural and data-quality properties.

        ``column_types`` accepts Python types, pandas dtype values, and the
        aliases ``"numeric"``, ``"integer"``, ``"string"`` and
        ``"datetime"``.  Python ``int`` and ``"integer"`` both accept whole
        number values stored as integers or integral floats.  Unknown string
        dtype specifications raise ``ValueError``.  ``ranges`` contains
        inclusive ``(minimum, maximum)`` bounds, with either bound allowed to
        be ``None``.  Missing values are always reported.  The score is 100
        minus the fraction of failed row/check opportunities, expressed as a
        percentage.
        """

        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas.DataFrame")

        required = list(required_columns or [])
        types = dict(column_types or {})
        value_ranges = dict(ranges or {})
        unique = list(unique_columns or [])
        dates = list(date_columns or [])
        report = ValidationReport(quality_score=100.0, checked_rows=len(data))
        missing_columns = sorted(
            (
                set(required)
                | set(types)
                | set(value_ranges)
                | set(unique)
                | set(dates)
            )
            - set(data.columns)
        )
        if missing_columns:
            report.errors.append(
                "Columns referenced by validation rules are missing: "
                + ", ".join(missing_columns)
            )

        active_checks = 1  # Missing-value check applies to every input column.
        failures = len(missing_columns)

        missing_by_column = data.isna().sum()
        missing_values = int(missing_by_column.sum())
        missing_rows = int(data.isna().any(axis=1).sum())
        if missing_values:
            details = ", ".join(
                f"{column} ({count})"
                for column, count in missing_by_column.items()
                if count
            )
            report.warnings.append(
                f"Found {missing_values} missing value(s) across {missing_rows} row(s): "
                + details
            )
            report.suggested_cleaning.append(
                "Impute, remove, or otherwise document missing values before analysis"
            )
            failures += missing_rows

        for column, expected in types.items():
            if column not in data:
                continue
            active_checks += 1
            invalid = _invalid_type_mask(data[column], expected)
            count = int(invalid.sum())
            if count:
                report.errors.append(
                    f"Column '{column}' has {count} value(s) that do not match "
                    f"the expected type {expected!r}"
                )
                report.suggested_cleaning.append(
                    f"Convert '{column}' to {expected!r} or remove invalid values"
                )
                failures += count

        for column, bounds in value_ranges.items():
            if column not in data:
                continue
            active_checks += 1
            lower, upper = bounds
            values = pd.to_numeric(data[column], errors="coerce")
            invalid = data[column].notna() & values.isna()
            if lower is not None:
                invalid |= values.notna() & (values < lower)
            if upper is not None:
                invalid |= values.notna() & (values > upper)
            count = int(invalid.sum())
            if count:
                report.errors.append(
                    f"Column '{column}' has {count} value(s) outside the range "
                    f"[{lower!r}, {upper!r}] or not numeric"
                )
                report.suggested_cleaning.append(
                    f"Review '{column}' values and clip, remove, or correct outliers"
                )
                failures += count

        for column in unique:
            if column not in data:
                continue
            active_checks += 1
            duplicate_rows = int(data.duplicated(subset=[column], keep=False).sum())
            if duplicate_rows:
                report.warnings.append(
                    f"Column '{column}' contains {duplicate_rows} duplicate row(s)"
                )
                report.suggested_cleaning.append(
                    f"Resolve duplicate keys in '{column}' before aggregation"
                )
                failures += duplicate_rows

        for column in dates:
            if column not in data:
                continue
            active_checks += 1
            parsed = pd.to_datetime(data[column], errors="coerce")
            invalid = data[column].notna() & parsed.isna()
            count = int(invalid.sum())
            if count:
                report.errors.append(
                    f"Column '{column}' has {count} value(s) that are not parseable dates"
                )
                report.suggested_cleaning.append(
                    f"Parse or remove invalid dates in '{column}'"
                )
                failures += count

        report.failed_checks = failures
        report.total_checks = len(data) * active_checks
        if missing_columns:
            report.quality_score = 0.0
        elif report.total_checks:
            report.quality_score = round(
                max(0.0, 100.0 * (1 - failures / report.total_checks)), 2
            )
        return report


def _invalid_type_mask(values: pd.Series, expected: Any) -> pd.Series:
    """Return a boolean mask for non-null values with an unexpected type."""

    present = values.notna()
    if expected is int:
        converted = pd.to_numeric(values, errors="coerce")
        return present & (converted.isna() | (converted % 1 != 0))
    if expected is float:
        return present & pd.to_numeric(values, errors="coerce").isna()
    if isinstance(expected, str):
        normalized = expected.lower()
        if normalized in {"numeric", "number", "float"}:
            return present & pd.to_numeric(values, errors="coerce").isna()
        if normalized in {"integer", "int"}:
            converted = pd.to_numeric(values, errors="coerce")
            return present & (
                converted.isna() | (converted % 1 != 0)
            )
        if normalized in {"datetime", "date", "datetime64"}:
            return present & pd.to_datetime(values, errors="coerce").isna()
        if normalized in {"string", "str"}:
            return present & ~values.map(lambda value: isinstance(value, str))
        try:
            expected = pd.api.types.pandas_dtype(expected)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Unknown column type specification: {expected!r}") from exc
    if expected is object:
        return pd.Series(False, index=values.index)
    try:
        if pd.api.types.is_dtype_equal(values.dtype, expected):
            return pd.Series(False, index=values.index)
    except (TypeError, ValueError):
        pass
    if isinstance(expected, type):
        return present & ~values.map(lambda value: isinstance(value, expected))
    raise ValueError(f"Unsupported column type specification: {expected!r}")


def validate_year_range(start_year: int, end_year: int) -> None:
    """Validate a year range for data queries.

    Parameters
    ----------
    start_year : int
        Start year.
    end_year : int
        End year.

    Raises
    ------
    ValueError
        If the year range is invalid.
    """
    current_year = datetime.now().year

    if start_year > end_year:
        raise ValueError(f"Start year {start_year} must be <= end year {end_year}")

    if end_year > current_year + 1:
        raise ValueError(f"End year {end_year} cannot be > {current_year + 1}")

    if start_year < 1900:
        raise ValueError(f"Start year {start_year} seems too early")
