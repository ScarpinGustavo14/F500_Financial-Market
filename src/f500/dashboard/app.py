import sys
from datetime import datetime
from pathlib import Path

if __name__ == "__main__" or "streamlit" in sys.modules:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st

from f500.cache import load_quotes, save_quotes
from f500.config import settings
from f500.dashboard.currency import format_currency_br, format_number_br, format_percent_br
from f500.dashboard.format import to_dataframe
from f500.providers import get_provider
from f500.providers.brapi import BrapiProvider
from f500.providers.universe import fetch_universe_quotes
from f500.scoring import rank

st.set_page_config(page_title="F500 — Value Betting", layout="wide", page_icon="🎯")

st.title("🎯 F500 — Motor de Value Betting (Ações & FIIs)")
st.caption(
    "Ranking de ativos por desconto em relação ao valor justo estimado — "
    "mesma lógica de +EV usada em apostas esportivas, aplicada a fundamentos de mercado."
)

SOURCE_LABELS = {
    "sample": "Exemplo (offline)",
    "brapi": "brapi.dev (tickers manuais)",
    "universe": "Top 150+150 mais negociados (ao vivo)",
}
UNIVERSE_LIMIT_PER_CLASS = 150

with st.sidebar:
    st.header("Configuração")

    source_name = st.selectbox(
        "Fonte de dados",
        options=list(SOURCE_LABELS),
        index=list(SOURCE_LABELS).index(settings.data_source)
        if settings.data_source in SOURCE_LABELS
        else 0,
        format_func=lambda s: SOURCE_LABELS[s],
    )
    if source_name in ("brapi", "universe") and not settings.brapi_token:
        st.warning(
            "Sem BRAPI_TOKEN configurado — a API pode limitar módulos de "
            "fundamentos. Veja .env.example.",
            icon="⚠️",
        )

    tickers: list[str] = []
    if source_name == "universe":
        st.caption(
            f"{UNIVERSE_LIMIT_PER_CLASS} ações + {UNIVERSE_LIMIT_PER_CLASS} FIIs mais "
            "negociados da B3, por volume. Atualizado sob demanda (não é ao vivo a cada acesso)."
        )
        _cached_quotes, _updated_at = load_quotes()
        if _updated_at:
            st.caption(
                f"Última atualização: {datetime.fromtimestamp(_updated_at):%d/%m/%Y %H:%M}"
            )
        else:
            st.caption("Ainda sem dados em cache.")

        if st.button("🔄 Atualizar dados agora"):
            progress_bar = st.progress(0.0, text="Buscando lista de ativos...")
            try:
                provider = BrapiProvider(token=settings.brapi_token)

                def _report_progress(done: int, total: int) -> None:
                    progress_bar.progress(done / total, text=f"Buscando fundamentos... {done}/{total}")

                fresh_quotes, failed_tickers = fetch_universe_quotes(
                    provider,
                    limit_per_class=UNIVERSE_LIMIT_PER_CLASS,
                    on_progress=_report_progress,
                )
                save_quotes(fresh_quotes)
                progress_bar.empty()
                st.success(f"{len(fresh_quotes)} ativos atualizados.")
                if failed_tickers:
                    st.caption(f"{len(failed_tickers)} tickers falharam e foram ignorados.")
            except Exception as exc:  # lista indisponível, rede, token inválido etc.
                progress_bar.empty()
                st.error(f"Falha ao atualizar: {exc}")
    else:
        default_tickers = (
            "PETR4, VALE3, ITUB4, WEGE3, TAEE11, CPLE6, "
            "MXRF11, HGLG11, KNRI11, XPML11, BTLG11, VISC11"
        )
        tickers_raw = st.text_area(
            "Tickers (separados por vírgula)", value=default_tickers, height=90
        )
        tickers = [t.strip().upper() for t in tickers_raw.split(",") if t.strip()]

    st.subheader("Retorno-alvo (yield mínimo exigido)")
    target_yield_stocks = (
        st.slider("Ações — método Bazin", 2.0, 15.0, settings.target_yield_stocks * 100, 0.5) / 100
    )
    target_yield_fiis = (
        st.slider("FIIs — dividend yield", 4.0, 15.0, settings.target_yield_fiis * 100, 0.5) / 100
    )

    st.subheader("Filtros")
    asset_class_filter = st.multiselect(
        "Classe de ativo", options=["Ação", "FII"], default=["Ação", "FII"]
    )
    min_confidence = st.slider("Confiança mínima (%)", 0, 100, 0, 10)

if source_name == "universe":
    quotes, _ = load_quotes()
    if not quotes:
        st.info(
            "Nenhum dado em cache ainda. Clique em '🔄 Atualizar dados agora' na "
            "barra lateral para buscar os ativos mais negociados."
        )
        st.stop()
else:
    if not tickers:
        st.info("Informe ao menos um ticker na barra lateral.")
        st.stop()

    provider = get_provider(source_name)

    try:
        quotes = provider.get_quotes(tickers)
    except Exception as exc:  # rede, rate limit, token inválido etc.
        st.error(f"Falha ao buscar cotações em '{source_name}': {exc}")
        st.stop()

    found_tickers = {q.ticker.upper() for q in quotes}
    missing = [t for t in tickers if t not in found_tickers]
    if missing:
        st.warning(f"Tickers não encontrados na fonte '{source_name}': {', '.join(missing)}")

    if not quotes:
        st.stop()

scores = rank(quotes, target_yield_stocks=target_yield_stocks, target_yield_fiis=target_yield_fiis)
df = to_dataframe(scores)

if not df.empty:
    df = df[df["Classe"].isin(asset_class_filter)]
    df = df[df["Confiança (%)"] >= min_confidence]

col1, col2, col3 = st.columns(3)
col1.metric("Ativos analisados", len(df))
col2.metric("Value bets (edge > 0)", int((df["Edge (%)"] > 0).sum()) if not df.empty else 0)
col3.metric(
    "Edge médio",
    format_percent_br(df["Edge (%)"].mean(), signed=True) if not df.empty else "-",
)

st.subheader("Ranking")
if df.empty:
    st.info("Nenhum ativo com dados suficientes para valuation nos filtros atuais.")
else:
    formatters = {
        "Preço": format_currency_br,
        "Edge (%)": lambda v: format_percent_br(v, signed=True),
        "Confiança (%)": format_percent_br,
        "Score": format_number_br,
    }
    styled = df.style.background_gradient(
        subset=["Score"], cmap="RdYlGn", vmin=-30, vmax=30
    ).format(formatters, na_rep="-")
    st.dataframe(styled, use_container_width=True, hide_index=True)

    st.caption(
        "**Edge** = desconto médio do preço em relação às estimativas de valor justo. "
        "**Confiança** = % dos métodos de valuation aplicáveis que tinham dados suficientes. "
        "**Score** = Edge × Confiança — ranking final, penalizando ativos com fundamentos incompletos."
    )

with st.expander("Metodologia"):
    st.markdown(
        """
- **Ações**: Número de Graham (`sqrt(22.5 × LPA × VPA)`) e método Bazin
  (`dividendos 12m ÷ yield-alvo`).
- **FIIs**: valor patrimonial por cota (P/VP) e valor justo implícito pelo
  dividend yield (`dividendos 12m ÷ yield-alvo`).
- Ativos com apenas um método disponível recebem confiança reduzida, o que
  penaliza o score final — análogo a apostar menos numa linha com pouca
  informação.
- Fonte de dados **"Exemplo (offline)"** usa números fictícios para
  demonstração; não usar para decisão de investimento real.
- Fonte **"Top 150+150 mais negociados"** busca da brapi.dev sob demanda
  (botão na barra lateral) e guarda em cache local — não refaz a busca a
  cada interação com a tela.
        """
    )