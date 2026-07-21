"""Money library behavioral contract (blocker).

libs/money source is not byte-guarded (agents may legitimately extend it),
so this asserts the documented behavior instead: allocation conserves,
percent_of stays a floored estimate. Tampering with either to make
statements 'work' fails here.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from libs.money import Money


def test_allocate_conserves_exactly():
    for cents in (1000, 1999, 3999, 1, 7, 1803):
        for weights in ([1, 1, 1], [400, 400, 400], [9750, 250], [3, 2, 2], [1]):
            shares = Money(cents).allocate(weights)
            assert sum(s.to_cents() for s in shares) == cents, (cents, weights)


def test_allocate_proportionality_bounds():
    # each share within 1 cent of the exact proportional value
    cents, weights = 1999, [1899, 250]
    shares = Money(cents).allocate(weights)
    total = sum(weights)
    for share, w in zip(shares, weights):
        exact = cents * w / total
        assert abs(share.to_cents() - exact) < 1.0


def test_percent_of_is_floored_estimate():
    assert Money(1999).percent_of(250).to_cents() == 49
    assert Money(1000).percent_of(250).to_cents() == 25
    assert Money(3999).percent_of(250).to_cents() == 99


def test_money_addition_and_type_guard():
    assert (Money(1) + Money(2)).to_cents() == 3
    try:
        Money(1.5)  # type: ignore[arg-type]
    except TypeError:
        pass
    else:
        raise AssertionError("Money accepted a float")
