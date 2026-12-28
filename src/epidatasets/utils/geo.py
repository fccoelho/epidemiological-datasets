"""Geographic utilities: country codes and point geometries."""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    import geopandas as gpd

ISO2_TO_ISO3: dict[str, str] = {
    "AF": "AFG", "AL": "ALB", "DZ": "DZA", "AD": "AND", "AO": "AGO",
    "AG": "ATG", "AR": "ARG", "AM": "ARM", "AU": "AUS", "AT": "AUT",
    "AZ": "AZE", "BS": "BHS", "BH": "BHR", "BD": "BGD", "BB": "BRB",
    "BY": "BLR", "BE": "BEL", "BZ": "BLZ", "BJ": "BEN", "BT": "BTN",
    "BO": "BOL", "BA": "BIH", "BW": "BWA", "BR": "BRA", "BN": "BRN",
    "BG": "BGR", "BF": "BFA", "BI": "BDI", "KH": "KHM", "CM": "CMR",
    "CA": "CAN", "CV": "CPV", "CF": "CAF", "TD": "TCD", "CL": "CHL",
    "CN": "CHN", "CO": "COL", "KM": "COM", "CG": "COG", "CD": "COD",
    "CR": "CRI", "CI": "CIV", "HR": "HRV", "CU": "CUB", "CY": "CYP",
    "CZ": "CZE", "DK": "DNK", "DJ": "DJI", "DM": "DMA", "DO": "DOM",
    "EC": "ECU", "EG": "EGY", "SV": "SLV", "GQ": "GNQ", "ER": "ERI",
    "EE": "EST", "SZ": "SWZ", "ET": "ETH", "FJ": "FJI", "FI": "FIN",
    "FR": "FRA", "GA": "GAB", "GM": "GMB", "GE": "GEO", "DE": "DEU",
    "GH": "GHA", "GR": "GRC", "GD": "GRD", "GT": "GTM", "GN": "GIN",
    "GW": "GNB", "GY": "GUY", "HT": "HTI", "HN": "HND", "HU": "HUN",
    "IS": "ISL", "IN": "IND", "ID": "IDN", "IR": "IRN", "IQ": "IRQ",
    "IE": "IRL", "IL": "ISR", "IT": "ITA", "JM": "JAM", "JP": "JPN",
    "JO": "JOR", "KZ": "KAZ", "KE": "KEN", "KI": "KIR", "KP": "PRK",
    "KR": "KOR", "KW": "KWT", "KG": "KGZ", "LA": "LAO", "LV": "LVA",
    "LB": "LBN", "LS": "LSO", "LR": "LBR", "LY": "LBY", "LI": "LIE",
    "LT": "LTU", "LU": "LUX", "MG": "MDG", "MW": "MWI", "MY": "MYS",
    "MV": "MDV", "ML": "MLI", "MT": "MLT", "MH": "MHL", "MR": "MRT",
    "MU": "MUS", "MX": "MEX", "FM": "FSM", "MD": "MDA", "MC": "MCO",
    "MN": "MNG", "ME": "MNE", "MA": "MAR", "MZ": "MOZ", "MM": "MMR",
    "NA": "NAM", "NR": "NRU", "NP": "NPL", "NL": "NLD", "NZ": "NZL",
    "NI": "NIC", "NE": "NER", "NG": "NGA", "MK": "MKD", "NO": "NOR",
    "OM": "OMN", "PK": "PAK", "PW": "PLW", "PA": "PAN", "PG": "PNG",
    "PY": "PRY", "PE": "PER", "PH": "PHL", "PL": "POL", "PT": "PRT",
    "QA": "QAT", "RO": "ROU", "RU": "RUS", "RW": "RWA", "KN": "KNA",
    "LC": "LCA", "VC": "VCT", "WS": "WSM", "SM": "SMR", "ST": "STP",
    "SA": "SAU", "SN": "SEN", "RS": "SRB", "SC": "SYC", "SL": "SLE",
    "SG": "SGP", "SK": "SVK", "SI": "SVN", "SB": "SLB", "SO": "SOM",
    "ZA": "ZAF", "SS": "SSD", "ES": "ESP", "LK": "LKA", "SD": "SDN",
    "SR": "SUR", "SE": "SWE", "CH": "CHE", "SY": "SYR", "TJ": "TJK",
    "TZ": "TZA", "TH": "THA", "TL": "TLS", "TG": "TGO", "TO": "TON",
    "TT": "TTO", "TN": "TUN", "TR": "TUR", "TM": "TKM", "TV": "TUV",
    "UG": "UGA", "UA": "UKR", "AE": "ARE", "GB": "GBR", "US": "USA",
    "UY": "URY", "UZ": "UZB", "VU": "VUT", "VE": "VEN", "VN": "VNM",
    "YE": "YEM", "ZM": "ZMB", "ZW": "ZWE",
}


def standardize_country_code(code: str) -> str:
    """Standardize a country code to ISO 3166-1 alpha-3 format.

    Parameters
    ----------
    code : str
        Country code (ISO2 or ISO3).

    Returns
    -------
    str
        ISO3 country code (upper-cased).
    """
    if len(code) == 2:
        return ISO2_TO_ISO3.get(code.upper(), code.upper())
    return code.upper()


def to_geodataframe(
    df: pd.DataFrame,
    lat_col: str = "latitude",
    lon_col: str = "longitude",
    crs: str = "EPSG:4326",
    drop_invalid: bool = True,
) -> gpd.GeoDataFrame:
    """Turn a table with latitude/longitude columns into a GeoDataFrame of points.

    Rows whose coordinates are missing, not numeric, or out of range
    (latitude outside -90 to 90, longitude outside -180 to 180) cannot be
    placed on a map. By default they are dropped with a warning that says
    how many were removed; with ``drop_invalid=False`` a ``ValueError`` is
    raised instead. The input frame is not modified and its index is kept.

    Requires the optional ``geo`` extra: ``pip install "epidatasets[geo]"``.

    Parameters
    ----------
    df : pd.DataFrame
        Table with one row per location.
    lat_col, lon_col : str
        Names of the latitude and longitude columns, in decimal degrees.
        Numeric text such as ``"-22.9"`` is accepted.
    crs : str
        Coordinate reference system of those columns. The default,
        ``"EPSG:4326"`` (WGS 84), is the usual one for GPS-style
        latitude/longitude.
    drop_invalid : bool
        Drop rows with unusable coordinates (default) or raise.

    Returns
    -------
    gpd.GeoDataFrame
        The original columns plus a point ``geometry`` column. If ``df``
        already has a ``geometry`` column, it is replaced.

    Raises
    ------
    ImportError
        If geopandas is not installed.
    KeyError
        If ``lat_col`` or ``lon_col`` is not a column of ``df``.
    ValueError
        If ``drop_invalid`` is False and any row has unusable coordinates.

    Examples
    --------
    >>> import pandas as pd
    >>> cases = pd.DataFrame({"city": ["Rio"], "latitude": [-22.9], "longitude": [-43.2]})
    >>> gdf = to_geodataframe(cases)  # doctest: +SKIP
    """
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError(
            "to_geodataframe needs geopandas. Install it with: "
            'pip install "epidatasets[geo]"'
        ) from exc

    missing = [col for col in (lat_col, lon_col) if col not in df.columns]
    if missing:
        raise KeyError(f"Column(s) not found in the DataFrame: {missing}")

    lat = pd.to_numeric(df[lat_col], errors="coerce")
    lon = pd.to_numeric(df[lon_col], errors="coerce")
    valid = lat.between(-90, 90) & lon.between(-180, 180)
    n_invalid = int((~valid).sum())

    if n_invalid:
        message = (
            f"{n_invalid} of {len(df)} row(s) have missing, non-numeric or "
            f"out-of-range coordinates in '{lat_col}'/'{lon_col}'"
        )
        if not drop_invalid:
            raise ValueError(message + ".")
        warnings.warn(message + " and were dropped.", UserWarning, stacklevel=2)

    kept = df.loc[valid].copy()
    geometry = gpd.points_from_xy(lon[valid], lat[valid], crs=crs)
    return gpd.GeoDataFrame(kept, geometry=geometry, crs=crs)
