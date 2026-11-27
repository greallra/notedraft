import pytest

from notedraft.codes import is_allowed, units_for


@pytest.mark.parametrize(
    ("minutes", "units"),
    [(7, 0), (8, 1), (15, 1), (22, 1), (23, 2), (30, 2), (45, 3), (52, 3), (53, 4), (60, 4), (120, 8)],
)
def test_units_for(minutes, units):
    assert units_for(minutes) == units


def test_allowed_codes():
    assert is_allowed("97153")
    assert not is_allowed("90837")  # psychotherapy code, not ABA
    assert not is_allowed("")
