import pytest


@pytest.mark.support
def test_package_can_be_imported():
    import factory

    assert factory.__name__ == "factory"
