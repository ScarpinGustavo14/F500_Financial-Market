import pytest

from f500.models import AssetQuote
from f500.valuation import compute_sector_benchmarks
from f500.valuation.fiis import dy_fair_value, pvp_fair_value, relative_pvp_fair_value
from f500.valuation.stocks import (
    bazin_fair_value,
    canslim_growth_score,
    dcf_fair_value,
    ddm_fair_value,
    graham_number,
    relative_pl_fair_value,
)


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


def test_dcf_fair_value_matches_manual_calculation():
    fair_value = dcf_fair_value(
        net_income=1000, shares_outstanding=100, growth_rate=0.10, discount_rate=0.12
    )
    # Reimplementação independente da fórmula (5 anos de projeção + valor
    # terminal de Gordon com terminal_growth padrão de 4%), pra validar a
    # implementação sem repetir o código dela.
    cash_flow = 1000.0
    present_value = 0.0
    for year in range(1, 6):
        cash_flow *= 1.10
        present_value += cash_flow / 1.12**year
    terminal_value = cash_flow * 1.04 / (0.12 - 0.04)
    present_value += terminal_value / 1.12**5
    assert fair_value == pytest.approx(present_value / 100)


def test_dcf_fair_value_clamps_extreme_growth_rate():
    capped = dcf_fair_value(net_income=1000, shares_outstanding=100, growth_rate=5.0, discount_rate=0.12)
    at_cap = dcf_fair_value(net_income=1000, shares_outstanding=100, growth_rate=0.25, discount_rate=0.12)
    assert capped == pytest.approx(at_cap)


@pytest.mark.parametrize(
    "net_income,shares,discount_rate",
    [(None, 100, 0.12), (0, 100, 0.12), (-1, 100, 0.12), (1000, None, 0.12), (1000, 0, 0.12), (1000, 100, 0.04)],
)
def test_dcf_fair_value_invalid_inputs_return_none(net_income, shares, discount_rate):
    assert dcf_fair_value(net_income, shares, growth_rate=0.1, discount_rate=discount_rate) is None


def test_ddm_fair_value_zero_growth_matches_bazin():
    assert ddm_fair_value(dividends_12m=6, growth_rate=0.0, required_return=0.06) == pytest.approx(
        bazin_fair_value(dividends_12m=6, target_yield=0.06)
    )


def test_ddm_fair_value_with_growth():
    # D1 = 6 * 1.03 = 6.18; valor justo = 6.18 / (0.06 - 0.03) = 206
    assert ddm_fair_value(dividends_12m=6, growth_rate=0.03, required_return=0.06) == pytest.approx(206.0)


@pytest.mark.parametrize("dividends,required_return", [(None, 0.06), (0, 0.06), (-1, 0.06), (6, 0)])
def test_ddm_fair_value_invalid_inputs_return_none(dividends, required_return):
    assert ddm_fair_value(dividends, growth_rate=0.0, required_return=required_return) is None


def test_relative_pl_fair_value():
    assert relative_pl_fair_value(eps=5, sector_median_pl=12) == pytest.approx(60.0)


@pytest.mark.parametrize("eps,sector_pl", [(None, 12), (0, 12), (-1, 12), (5, None), (5, 0), (5, -1)])
def test_relative_pl_fair_value_invalid_inputs_return_none(eps, sector_pl):
    assert relative_pl_fair_value(eps, sector_pl) is None


def test_relative_pvp_fair_value():
    assert relative_pvp_fair_value(book_value_per_share=100, sector_median_pvp=1.1) == pytest.approx(110.0)


@pytest.mark.parametrize(
    "bvps,sector_pvp", [(None, 1.1), (0, 1.1), (-5, 1.1), (100, None), (100, 0), (100, -1)]
)
def test_relative_pvp_fair_value_invalid_inputs_return_none(bvps, sector_pvp):
    assert relative_pvp_fair_value(bvps, sector_pvp) is None


def test_canslim_growth_score_strong_stock_scores_near_100():
    fundamentals = {
        "earnings_growth_5y": 30.0,
        "revenue_growth_5y": 20.0,
        "roe": 25.0,
        "roic": 20.0,
        "net_margin": 20.0,
        "debt_equity": 0.3,
    }
    assert canslim_growth_score(fundamentals) == pytest.approx(100.0)


def test_canslim_growth_score_weak_stock_scores_near_0():
    fundamentals = {
        "earnings_growth_5y": -10.0,
        "revenue_growth_5y": -5.0,
        "roe": 0.0,
        "roic": 0.0,
        "net_margin": 0.0,
        "debt_equity": 5.0,
    }
    assert canslim_growth_score(fundamentals) == pytest.approx(0.0)


def test_canslim_growth_score_returns_none_with_insufficient_data():
    assert canslim_growth_score({"earnings_growth_5y": 20.0}) is None


def test_canslim_growth_score_returns_none_when_empty():
    assert canslim_growth_score({}) is None


def _stock_quote(ticker: str, sector, pl: float | None) -> AssetQuote:
    return AssetQuote(
        ticker=ticker,
        name=ticker,
        asset_class="stock",
        market="B3",
        currency="BRL",
        price=10,
        sector=sector,
        fundamentals={"pl": pl} if pl is not None else {},
    )


def test_compute_sector_benchmarks_needs_minimum_sample():
    quotes = [_stock_quote("A4", "Financeiro", 10), _stock_quote("B4", "Financeiro", 12)]
    assert compute_sector_benchmarks(quotes) == {}


def test_compute_sector_benchmarks_median_with_enough_sample():
    quotes = [
        _stock_quote("A4", "Financeiro", 10),
        _stock_quote("B4", "Financeiro", 12),
        _stock_quote("C4", "Financeiro", 14),
    ]
    benchmarks = compute_sector_benchmarks(quotes)
    assert benchmarks[("stock", "Financeiro")] == pytest.approx(12.0)


def test_compute_sector_benchmarks_missing_sector_falls_back_to_geral():
    quotes = [
        _stock_quote("A4", None, 10),
        _stock_quote("B4", None, 12),
        _stock_quote("C4", None, 14),
    ]
    benchmarks = compute_sector_benchmarks(quotes)
    assert benchmarks[("stock", "Geral")] == pytest.approx(12.0)