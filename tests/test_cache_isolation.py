"""The test suite must not leak cached API responses between tests, or into
the developer's real cache.

Every accessor defaults its cache to ``~/.cache/epidatasets/<source>``. The
autouse ``isolated_home`` fixture (conftest.py) therefore points ``~`` at a
temporary directory per *test*. It used to be per session, which kept the real
cache clean but let a mocked default-accessor test hand its fixture payloads to
every later test in the run: ``tests/test_accessors.py`` sorts before
``tests/test_ecdc_atlas.py``, and its one-measure dengue catalogue made the live
``test_live_local_vs_travel_split`` see no locally-acquired or travel-associated
cases (CI run 51572561923 on 4d3db92).

A leak is cross-test by nature, so the regression test is an ordered pair: the
first test caches a mocked payload through a default accessor, the second must
see its own mock rather than that cache.
"""

import os
import sys
from pathlib import Path

import pytest
import responses

from epidatasets.sources.ecdc_atlas import ECDCAtlasAccessor

TOPICS_URL = f"{ECDCAtlasAccessor.REST_BASE}/GetHealthTopics"
DATASETS_URL = f"{ECDCAtlasAccessor.REST_BASE}/GetDatasetsForHealthTopic"
TOPICS = {"HealthTopics": [{"Code": "DENGUE", "Id": 16, "Label": "Dengue"}]}

#: What the first test of the pair observed; read by the second.
_left_behind: dict[str, object] = {}


def _default_cache_dir() -> Path:
    """The cache directory an accessor with no explicit ``cache_dir`` uses."""
    return Path(os.path.expanduser("~")) / ".cache" / "epidatasets" / "ecdc_atlas"


def _cached_files(cache: Path) -> list[str]:
    return sorted(path.name for path in cache.glob("*.json")) if cache.is_dir() else []


def _mock_catalogue(dataset_codes: list[str]) -> None:
    """Answer the two discovery calls ``list_datasets`` makes."""
    responses.add(responses.GET, TOPICS_URL, json=TOPICS)
    responses.add(
        responses.GET,
        DATASETS_URL,
        json={
            "Datasets": [
                {"Code": code, "Id": 27 + i, "IsDefault": False}
                for i, code in enumerate(dataset_codes)
            ]
        },
    )


@responses.activate
def test_a_default_accessor_caches_under_the_tests_own_home():
    """First half of the pair: a mocked default accessor writes a cache."""
    _mock_catalogue(["CURRENT.GENERAL"])

    datasets = ECDCAtlasAccessor().list_datasets("DENGUE")

    assert datasets["dataset_code"].tolist() == ["CURRENT.GENERAL"]
    cached = _cached_files(_default_cache_dir())
    assert cached, "the mocked response was expected to be written to disk"
    _left_behind["home"] = os.path.expanduser("~")
    _left_behind["cached"] = cached


@responses.activate
def test_the_next_test_sees_its_own_mock_not_the_previous_cache():
    """Second half of the pair: the earlier cache is gone, the mock is heard."""
    if "home" not in _left_behind:  # selected on its own
        pytest.skip("only meaningful after the first test of this file")
    assert os.path.expanduser("~") != _left_behind["home"]
    assert _cached_files(_default_cache_dir()) == []
    _mock_catalogue(["CURRENT.GENERAL", "2025.EVD.YEARLY.PUBLIC.V1"])

    datasets = ECDCAtlasAccessor().list_datasets("DENGUE")

    assert datasets["dataset_code"].tolist() == [
        "CURRENT.GENERAL",
        "2025.EVD.YEARLY.PUBLIC.V1",
    ]


@pytest.mark.skipif(sys.platform == "win32", reason="pwd is POSIX-only")
def test_the_developers_real_cache_is_never_touched():
    """``~`` during a test is never the account's real home directory."""
    # Imported here, not at module level: ``pwd`` does not exist on Windows,
    # and a top-level import made the whole file fail to collect there.
    import pwd

    real_home = Path(pwd.getpwuid(os.getuid()).pw_dir).resolve()

    assert Path(os.path.expanduser("~")).resolve() != real_home
    assert not _default_cache_dir().resolve().is_relative_to(real_home)


def test_a_default_cache_works_on_a_machine_that_has_none_yet():
    """A component with a default cache must not need another one to have
    created the parent directory first.

    ``CacheManager`` called ``mkdir`` without ``parents=True``, so on a fresh
    machine (no ``~/.cache/epidatasets`` yet) building ``NewsAggregator()``
    failed with ``FileNotFoundError`` before it could reject an unknown
    source. ``test_unknown_source_raises`` only passed because an earlier
    test in the run had left that directory behind.
    """
    from epidatasets.newsfeeds import NewsAggregator

    assert not _default_cache_dir().parent.exists()

    with pytest.raises(KeyError):
        NewsAggregator().fetch(sources=["nonexistent"])

    assert (
        Path(os.path.expanduser("~"), ".cache", "epidatasets", "newsfeeds").is_dir()
    )
