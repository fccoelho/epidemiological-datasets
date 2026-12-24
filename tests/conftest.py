"""Pytest configuration for epidatasets tests."""

import os

import pytest


def pytest_configure(config: pytest.Config) -> None:
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "external_api: marks tests that call external APIs"
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip external API tests when disabled."""
    skip_external = (
        config.getoption("-m") == "not external_api"
        or os.environ.get("SKIP_EXTERNAL_TESTS", "false").lower() == "true"
    )

    if skip_external:
        skip_marker = pytest.mark.skip(reason="External API tests disabled")
        for item in items:
            if "external_api" in item.keywords:
                item.add_marker(skip_marker)


def requires_external_api(func):
    """Mark test as external API and skip when disabled."""
    func = pytest.mark.external_api(func)
    return pytest.mark.skipif(
        os.getenv("SKIP_EXTERNAL_TESTS", "false").lower() == "true",
        reason="External API tests disabled",
    )(func)


@pytest.fixture(scope="session")
def test_cache_dir(tmp_path_factory):
    """Provide a temporary cache directory for tests."""
    return tmp_path_factory.mktemp("cache")


@pytest.fixture(scope="session", autouse=True)
def isolated_home(tmp_path_factory):
    """Point ``~`` at a temporary directory for the whole test session.

    Every accessor defaults its cache to ``~/.cache/epidatasets/<source>``.
    With the real home in place, a test that mocks HTTP while using a default
    accessor persists its fixture payloads there (7-day discovery TTL), and
    the next real query on that machine reads them back as live data — a
    mocked dengue catalogue with a single "Reported cases" measure silently
    removed the locally-acquired / travel-associated split for a week.
    """
    home = tmp_path_factory.mktemp("home")
    saved = {key: os.environ.get(key) for key in ("HOME", "USERPROFILE")}
    os.environ["HOME"] = str(home)
    os.environ["USERPROFILE"] = str(home)
    try:
        yield home
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
