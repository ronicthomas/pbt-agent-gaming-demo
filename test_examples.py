"""Traditional example-based tests. Fixed inputs -> fixed outputs -> easy to game."""
import pytest

from impl import chunk


def test_basic_overlap():
    assert chunk(list("abcdefgh"), 4, 1) == [list("abcd"), list("defg"), list("gh")]


def test_heavy_overlap():
    assert chunk(list("abcdef"), 3, 2) == [
        list("abc"), list("bcd"), list("cde"), list("def"),
    ]


def test_empty():
    assert chunk([], 4, 1) == []


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk(list("abc"), 2, 2)
