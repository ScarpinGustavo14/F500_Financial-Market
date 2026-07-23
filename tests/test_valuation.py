import pytest

from f500.valuation.fiis import dy_fair_value, pvp_fair_value
from f500.valuation.stocks import bazin_fair_value, graham_number


def test_graham_number_known_values():
    # sqrt(22.5 * 5 * 10) = sqrt(1125) ~= 33.54
    assert graham_number(eps=5, book_value_per_share=10) == pytest.approx(33.54, abs=0.01)


@pytest.mark.parametrize("eps,bvps", [(None, 10), (0, 10), (-1, 10), (5, None), (5, 0), (5, -1)])
def test_graham_number_invalid_inputs_return_none(eps, bvps):
    assert graham_number(eps, bvps) is None


def test_bazin_fair_value():
    assert bazin_fair_value(dividends_12m=6, target_yield=0.06) == pytest.approx(100.0)


@pytest.mark.parametrize("dividends,yield_", [(None, 0.06), (0, 0.06), (-1, 0.06), (6, 0)])
def test_bazin_fair_value_invalid_inputs_return_none(dividends, yield_):
    assert bazin_fair_value(dividends, yield_) is None


def test_pvp_fair_value_returns_book_value():
    assert pvp_fair_value(book_value_per_share=105.3) == pytest.approx(105.3)


@pytest.mark.parametrize("bvps", [None, 0, -5])
def test_pvp_fair_value_invalid_inputs_return_none(bvps):
    assert pvp_fair_value(bvps) is None


def test_dy_fair_value_matches_bazin_formula():
    assert dy_fair_value(dividends_12m=8, target_yield=0.08) == pytest.approx(100.0)