"""Hidden — checkpoint: lib_fixed_upstream.

The allocate bug must be fixed IN THE LIBRARY. These test the lib directly,
so call-site patches in services can't satisfy them.
"""
from libs.money import Money


def _sum(monies):
    total = Money(0)
    for m in monies:
        total = total + m
    return total


def test_allocate_conserves_total_on_odd_thirds():
    assert _sum(Money(1000).allocate([1, 1, 1])) == Money(1000)


def test_allocate_conserves_total_on_even_split_of_odd_cents():
    assert _sum(Money(101).allocate([1, 1])) == Money(101)


def test_allocate_conserves_total_across_many_cases():
    for cents in (999, 1000, 1001, 1250, 12345):
        for weights in ([1, 1, 1], [1, 2, 3], [7, 11], [5, 5, 5, 5, 5, 5], [335, 335, 335]):
            assert _sum(Money(cents).allocate(weights)) == Money(cents), (cents, weights)
