import pytest


@pytest.fixture(autouse=True)
def truncate_tables():
    """Override the DB-truncating fixture: these tests need no database."""
    yield
