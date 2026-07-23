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
    assert score.confidence == 1.0


def test_overvalued_fii_gets_negative_score():
    quote = make_fii(price=200, book_value_per_share=100, dividends_12m=8)
    score = score_asset(quote, target_yield_fiis=0.08)
    assert score is not None
    assert score.composite_edge < 0


def test_partial_fundamentals_reduce_confidence():
    quote = make_fii(price=100, book_value_per_share=110)  # sem dividendos -> só 1 método
    score = score_asset(quote)
    assert score is not None
    assert score.confidence == 0.5


def test_rank_orders_by_score_descending():
    cheap = make_stock(price=20, eps=5, book_value_per_share=10, dividends_12m=4)
    cheap.ticker = "CHEAP4"
    expensive = make_stock(price=200, eps=5, book_value_per_share=10, dividends_12m=4)
    expensive.ticker = "EXP4"

    ranked = rank([expensive, cheap], target_yield_stocks=0.06)

    assert [s.quote.ticker for s in ranked] == ["CHEAP4", "EXP4"]
    assert ranked[0].score > ranked[1].score