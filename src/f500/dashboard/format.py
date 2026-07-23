import pandas as pd

from f500.dashboard.currency import format_currency_br
from f500.scoring import AssetScore

METHOD_LABELS = {
    "graham_number": "Graham",
    "bazin": "Bazin (DY)",
    "pvp": "P/VP (VP/cota)",
    "dividend_yield": "DY-implícito",
}

ASSET_CLASS_LABELS = {"stock": "Ação", "fii": "FII"}


def to_dataframe(scores: list[AssetScore]) -> pd.DataFrame:
    rows = []
    for s in scores:
        row = {
            "Ticker": s.quote.ticker,
            "Nome": s.quote.name,
            "Classe": ASSET_CLASS_LABELS.get(s.quote.asset_class, s.quote.asset_class),
            "Setor": s.quote.sector or "-",
            "Preço": round(s.quote.price, 2),
        }
        for estimate in s.estimates:
            label = METHOD_LABELS.get(estimate.method, estimate.method)
            row[label] = round(estimate.fair_value, 2)
        row["Edge (%)"] = round(s.composite_edge * 100, 2)
        row["Confiança (%)"] = round(s.confidence * 100, 0)
        row["Score"] = round(s.score * 100, 2)
        rows.append(row)

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    # Colunas de método (Graham, Bazin, P/VP...) variam por ativo/classe e viram
    # NaN quando o método não se aplica. O grid interativo do Streamlit ignora
    # o na_rep do Styler do pandas para células NaN e renderiza "None", então
    # formatamos essas colunas como string (em formato contábil BR) aqui em vez
    # de deixar por conta dele.
    fixed_cols = {"Ticker", "Nome", "Classe", "Setor", "Preço", "Edge (%)", "Confiança (%)", "Score"}
    for col in df.columns:
        if col not in fixed_cols:
            df[col] = df[col].map(format_currency_br)

    return df.sort_values("Score", ascending=False).reset_index(drop=True)