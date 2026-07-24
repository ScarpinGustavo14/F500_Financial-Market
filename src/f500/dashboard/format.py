import pandas as pd

from f500.dashboard.currency import format_currency_br
from f500.scoring import AssetScore

METHOD_LABELS = {
    "graham_number": "Graham",
    "bazin": "Bazin (DY)",
    "dcf": "DCF",
    "ddm": "MDD (DDM)",
    "relative_pl": "Relativo (P/L setor)",
    "pvp": "P/VP (VP/cota)",
    "dividend_yield": "DY-implícito",
    "relative_pvp": "Relativo (P/VP setor)",
}

ASSET_CLASS_LABELS = {"stock": "Ação", "fii": "FII"}

# Colunas que NÃO devem passar pelo format_currency_br abaixo: texto (fica
# como está) e as numéricas que o dashboard precisa usar como número antes
# de formatar pra exibição -- Preço/Confiança nunca são NaN; Edge/Score/
# Growth Score podem ser NaN quando `include_unscored=True` inclui ativos
# sem estimativa, mas alimentam métricas (Edge médio, contagem de value
# bets) e o gradiente de cor do Score antes de virarem texto -- ver
# `dashboard/app.py`.
TEXT_COLS = {"Ticker", "Nome", "Classe", "Setor"}
NUMERIC_COLS = {"Preço", "Edge (%)", "Confiança (%)", "Score", "Growth Score"}


def to_dataframe(scores: list[AssetScore]) -> pd.DataFrame:
    """Monta o dataframe de exibição na ordem em que `scores` chegou --
    `scoring.rank()` já entrega ordenado (score descendente, com os ativos
    sem dado suficiente, se incluídos, no fim). Não reordena aqui pra não
    embaralhar esse critério com o sort instável do pandas em colunas com
    muitos NaN (quando `include_unscored=True`)."""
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
        row["Growth Score"] = round(s.growth_score, 1) if s.growth_score is not None else float("nan")
        rows.append(row)

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    # Colunas de método (Graham, Bazin, P/VP...) variam por ativo/classe e viram
    # NaN quando o método não se aplica. O grid interativo do Streamlit ignora
    # o na_rep do Styler do pandas para células NaN e renderiza "None", então
    # formatamos essas colunas como string (em formato contábil BR) aqui em vez
    # de deixar por conta dele.
    for col in df.columns:
        if col not in TEXT_COLS and col not in NUMERIC_COLS:
            df[col] = df[col].map(format_currency_br)

    return df.reset_index(drop=True)
