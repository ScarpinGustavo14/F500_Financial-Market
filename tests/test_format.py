import math

from f500.dashboard.format import to_dataframe
from f500.models import AssetQuote
from f500.scoring import rank


def _stock_quote(ticker="PETR4", sector="Energia", **fundamentals):
    return AssetQuote(
        ticker=ticker,
        name="Petrobras",
        asset_class="stock",
        market="B3",
        currency="BRL",
        price=42.58,
        sector=sector,
        fundamentals=fundamentals,
    )


def test_to_dataframe_keeps_text_columns_as_plain_text():
    quote = _stock_quote(eps=5, book_value_per_share=10, dividends_12m=4)
    scores = rank([quote], target_yield_stocks=0.06)

    df = to_dataframe(scores)

    assert df.loc[0, "Ticker"] == "PETR4"
    assert df.loc[0, "Nome"] == "Petrobras"
    assert df.loc[0, "Classe"] == "Ação"
    assert df.loc[0, "Setor"] == "Energia"


def test_to_dataframe_formats_method_columns_as_currency_strings():
    quote = _stock_quote(eps=5, book_value_per_share=10, dividends_12m=4)
    scores = rank([quote], target_yield_stocks=0.06)

    df = to_dataframe(scores)

    assert df.loc[0, "Graham"].startswith("R$")
    assert df.loc[0, "Preço"] == 42.58  # Preço fica numérico (nunca é NaN)


def test_to_dataframe_leaves_edge_score_growth_score_numeric_for_unscored_row():
    no_data = _stock_quote(ticker="NODATA4")
    scores = rank([no_data], include_unscored=True)

    df = to_dataframe(scores)

    # Precisam continuar numéricas (não string) aqui -- o dashboard usa
    # esses valores em cálculos (Edge médio, gradiente do Score) antes de
    # formatar pra exibição.
    assert math.isnan(df.loc[0, "Edge (%)"])
    assert math.isnan(df.loc[0, "Score"])
    assert math.isnan(df.loc[0, "Growth Score"])
    assert df.loc[0, "Confiança (%)"] == 0.0
