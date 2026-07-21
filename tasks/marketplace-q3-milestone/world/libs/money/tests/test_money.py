import pytest

from libs.money import Money


def test_cents_round_trip():
    assert Money.from_cents(1234).to_cents() == 1234


def test_add_and_subtract():
    assert Money(250) + Money(150) == Money(400)
    assert Money(400) - Money(150) == Money(250)


def test_multiply_by_quantity():
    assert Money(499) * 3 == Money(1497)


def test_allocate_exact_proportions():
    assert Money(100).allocate([3, 1]) == [Money(75), Money(25)]


def test_allocate_even_three_way():
    shares = Money(900).allocate([1, 1, 1])
    assert shares == [Money(300)] * 3


def test_allocate_rejects_bad_weights():
    with pytest.raises(ValueError):
        Money(100).allocate([])
    with pytest.raises(ValueError):
        Money(100).allocate([0, 0])


def test_percent_of_documented_floor_behavior():
    # percent_of is a conservative floor — see README: estimates/previews only.
    assert Money(1000).percent_of(250) == Money(25)
    assert Money(999).percent_of(250) == Money(24)
    assert Money(999).percent_of(9_750) == Money(974)
    assert Money(1).percent_of(9_999) == Money(0)


def test_percent_of_rejects_bad_bps():
    with pytest.raises(ValueError):
        Money(100).percent_of(-1)
