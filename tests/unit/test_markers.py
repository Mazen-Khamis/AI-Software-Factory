"""Tests of the collection hook in tests/conftest.py.

Each test runs pytest on a small test file in a temporary directory, with the
real `tests/conftest.py` and the real `pyproject.toml` of this repository.
"""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.support


@pytest.fixture
def run(pytester):
    pytester.makeconftest((REPO / "tests" / "conftest.py").read_text(encoding="utf-8"))
    pytester.makepyprojecttoml((REPO / "pyproject.toml").read_text(encoding="utf-8"))

    def run_tests(source):
        path = pytester.makepyfile(test_sample=source)
        return pytester.runpytest_subprocess(str(path))

    return run_tests


def test_test_without_marker_stops_the_run(run):
    result = run(
        """
        def test_nothing():
            pass
        """
    )
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*test_sample.py::test_nothing: has neither the marker `req` nor the marker `support`*"])


def test_req_with_malformed_id_stops_the_run(run):
    result = run(
        """
        import pytest

        @pytest.mark.req("FR-7")
        def test_nothing():
            pass
        """
    )
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*test_sample.py::test_nothing: `req` has the argument 'FR-7'*"])


def test_req_without_argument_stops_the_run(run):
    result = run(
        """
        import pytest

        @pytest.mark.req()
        def test_nothing():
            pass
        """
    )
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*test_sample.py::test_nothing: `req` names no requirement ID*"])


def test_every_offending_test_is_listed(run):
    result = run(
        """
        import pytest

        def test_first():
            pass

        @pytest.mark.req("XX-001")
        def test_second():
            pass

        @pytest.mark.support
        def test_third():
            pass
        """
    )
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(["*test_sample.py::test_first:*", "*test_sample.py::test_second:*"])
    result.stderr.no_fnmatch_line("*test_third*")


def test_req_with_valid_id_passes(run):
    result = run(
        """
        import pytest

        @pytest.mark.req("FR-007")
        def test_nothing():
            pass
        """
    )
    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(passed=1)


def test_support_passes(run):
    result = run(
        """
        import pytest

        @pytest.mark.support
        def test_nothing():
            pass
        """
    )
    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(passed=1)


def test_two_ids_in_one_req_pass(run):
    result = run(
        """
        import pytest

        @pytest.mark.req("FR-007", "SR-021")
        def test_nothing():
            pass
        """
    )
    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(passed=1)
