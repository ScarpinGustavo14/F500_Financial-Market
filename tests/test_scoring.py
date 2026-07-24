import math

import pytest

from f500.models import AssetQuote
from f500.scoring import rank, score_asset


def make_stock(price, eps=None, book_value_per_share=None, dividends_12m=None):
    return AssetQuote(
        ticker="TEST4",
        name="Test Co",
        asset_class="stock",
        market="B3",
        currency="BRL",
        price=price,
        fundamentals={
            k: v
            for k, v in {
                "eps": eps,
                "book_value_per_share": book_value_per_share,
                "dividends_12m": dividends_12m,
            }.items()
            if v is not None
        },
    )


def make_fii(price, book_value_per_share=None, dividends_12m=None):
    return AssetQuote(
        ticker="TEST11",
        name="Test FII",
        asset_class="fii",
        market="B3",
        currency="BRL",
        price=price,
        fundamentals={
            k: v
            for k, v in {
                "book_value_per_share": book_value_per_share,
                "dividends_12m": dividends_12m,
            }.items()
            if v is not None
        },
    )


def test_score_asset_returns_none_without_fundamentals():
    quote = make_stock(price=10)
    assert score_asset(quote) is None


def test_undervalued_stock_gets_positive_score():
    # Graham ~ sqrt(22.5*5*10) ~= 33.5, Bazin = 4/0.06 ~= 66.7 -> preço 20 é um desconto grande
    quote = make_stock(price=20, eps=5, book_value_per_share=10, dividends_12m=4)
    score = score_asset(quote, target_yield_stocks=0.06)
    assert score is not None
    assert score.composite_edge > 0
    # graham, bazin, ddm se aplicam (3 dos 5 métodos de ação) -- dcf precisa
    # de net_income/shares_outstanding, relativo precisa de sector_benchmarks
    assert score.confidence == pytest.approx(3 / 5)


def test_overvalued_fii_gets_negative_score():
    quote = make_fii(price=200, book_value_per_share=100, dividends_12m=8)
    score = score_asset(quote, target_yield_fiis=0.08)
    assert score is not None
    assert score.composite_edge < 0


def test_partial_fundamentals_reduce_confidence():
    quote = make_fii(price=100, book_value_per_share=110)  # sem dividendos -> só 1 método
    score = score_asset(quote)
    assert score is not None
    # pvp se aplica (1 dos 3 métodos de FII) -- dy precisa de dividendos_12m,
    # relativo precisa de sector_benchmarks
    assert score.confidence == pytest.approx(1 / 3)


def test_rank_orders_by_score_descending():
    cheap = make_stock(price=20, eps=5, book_value_per_share=10, dividends_12m=4)
    cheap.ticker = "CHEAP4"
    expensive = make_stock(price=200, eps=5, book_value_per_share=10, dividends_12m=4)
    expensive.ticker = "EXP4"

    ranked = rank([expensive, cheap], target_yield_stocks=0.06)

    assert [s.quote.ticker for s in ranked] == ["CHEAP4", "EXP4"]
    assert ranked[0].score > ranked[1].score


def test_rank_omits_assets_without_estimates_by_default():
    scored = make_stock(price=20, eps=5, book_value_per_share=10, dividends_12m=4)
    no_data = make_stock(price=10)
    no_data.ticker = "NODATA4"

    ranked = rank([scored, no_data], target_yield_stocks=0.06)

    assert [s.quote.ticker for s in ranked] == ["TEST4"]


def test_rank_include_unscored_appends_no_data_assets_at_the_end():
    scored = make_stock(price=20, eps=5, book_value_per_share=10, dividends_12m=4)
    no_data = make_stock(price=10)
    no_data.ticker = "NODATA4"

    ranked = rank([no_data, scored], target_yield_stocks=0.06, include_unscored=True)

    assert [s.quote.ticker for s in ranked] == ["TEST4", "NODATA4"]
    placeholder = ranked[1]
    assert placeholder.estimates == []
    assert placeholder.confidence == 0.0
    assert math.isnan(placeholder.composite_edge)
    assert math.isnan(placeholder.score)


def test_rank_growth_score_only_computed_for_stocks():
    fii = make_fii(price=100, book_value_per_share=110)
    ranked = rank([fii], include_unscored=True)
    assert ranked[0].growth_score is None


def test_rank_computes_relative_pl_when_sector_has_enough_peers():
    quotes = []
    for i, pl in enumerate([10.0, 12.0, 14.0], start=1):
        q = make_stock(price=50, eps=5, book_value_per_share=10, dividends_12m=4)
        q.ticker = f"SEC{i}4"
        q.sector = "Financeiro"
        q.fundamentals["pl"] = pl
        quotes.append(q)

    ranked = rank(quotes, target_yield_stocks=0.06)
    methods = {e.method for s in ranked for e in s.estimates}
    assert "relative_pl" in methods