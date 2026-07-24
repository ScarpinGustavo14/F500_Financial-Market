import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

if __name__ == "__main__" or "streamlit" in sys.modules:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st
from matplotlib import colormaps

from f500.cache import load_quotes, save_quotes
from f500.config import settings
from f500.dashboard.currency import format_currency_br, format_number_br, format_percent_br
from f500.dashboard.format import to_dataframe
from f500.market_hours import is_market_hours
from f500.providers import get_provider
from f500.providers.bolsai import BolsaiProvider
from f500.providers.universe import fetch_universe_quotes
from f500.scoring import rank

B3_TZ = ZoneInfo("America/Sao_Paulo")


def _score_gradient_colors(values: pd.Series, vmin: float, vmax: float) -> list[str]:
    """Cor de fundo por linha pra coluna Score, calculada a partir dos
    valores NUMÉRICOS antes de virarem texto formatado -- Styler.background_gradient
    não dá pra usar direto porque a coluna precisa virar string antes de
    chegar no st.dataframe (ver comentário acima de onde isso é chamado)."""
    cmap = colormaps["RdYlGn"]
    colors = []
    for value in values:
        if pd.isna(value):
            colors.append("")
            continue
        norm = (min(max(value, vmin), vmax) - vmin) / (vmax - vmin)
        r, g, b, _a = cmap(norm)
        colors.append(f"background-color: rgba({int(r * 255)}, {int(g * 255)}, {int(b * 255)}, 0.85)")
    return colors

st.set_page_config(page_title="F500 — Value Betting", layout="wide", page_icon="🎯")

st.title("🎯 F500 — Motor de Value Betting (Ações & FIIs)")
st.caption(
    "Ranking de ativos por desconto em relação ao valor justo estimado — "
    "mesma lógica de +EV usada em apostas esportivas, aplicada a fundamentos de mercado."
)

SOURCE_LABELS = {
    "sample": "Exemplo (offline)",
    "brapi": "brapi.dev (tickers manuais)",
    "bolsai": "bolsai (tickers manuais, fundamentos TTM)",
    "universe": "Top N+N mais negociados (ao vivo)",
}
BOLSAI_FREE_DAILY_LIMIT = 200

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
    if source_name == "bolsai" and not settings.bolsai_api_key:
        st.warning(
            "Sem BOLSAI_API_KEY configurado — gere uma chave grátis em "
            "usebolsai.com (login Google) e configure no .env.",
            icon="⚠️",
        )

    tickers: list[str] = []
    if source_name == "universe":
        st.caption(
            "Lista os ativos mais negociados da B3 por volume (via brapi.dev) "
            "e busca os fundamentos de cada um na bolsai."
        )

        col_n_stocks, col_n_fiis = st.columns(2)
        n_stocks = col_n_stocks.number_input("Quantidade de ações", min_value=1, max_value=100, value=50)
        n_fiis = col_n_fiis.number_input("Quantidade de FIIs", min_value=1, max_value=100, value=50)

        estimated_requests = n_stocks + n_fiis
        budget_msg = (
            f"Isso vai usar aproximadamente {estimated_requests} requisições da bolsai "
            f"hoje (plano free: {BOLSAI_FREE_DAILY_LIMIT}/dia)."
        )
        if estimated_requests > BOLSAI_FREE_DAILY_LIMIT:
            st.warning(budget_msg + " Isso excede a cota diária — reduza os limites acima.", icon="⚠️")
        else:
            st.caption(budget_msg)

        _cached_quotes, _updated_at, _reference_at = load_quotes()
        if _reference_at:
            st.caption(
                f"Corte em cache: {datetime.fromtimestamp(_reference_at, tz=B3_TZ):%d/%m/%Y %H:%M}"
            )
        else:
            st.caption("Ainda sem dados em cache.")

        st.subheader("Corte de referência")
        # `value=` só deve inicializar o widget uma vez -- se recalculássemos
        # now_sp a cada rerun e passássemos direto como value, o Streamlit
        # descartaria a escolha do usuário e voltaria pro horário atual a
        # cada interação (ex: mexer num slider). Por isso o default só entra
        # no session_state na primeira renderização.
        now_sp = datetime.now(B3_TZ)
        st.session_state.setdefault("universe_reference_date", now_sp.date())
        st.session_state.setdefault("universe_reference_time", now_sp.time().replace(microsecond=0, second=0))
        reference_date = st.date_input("Data do corte", key="universe_reference_date")
        reference_time = st.time_input("Horário do corte", key="universe_reference_time")
        reference_dt = datetime.combine(reference_date, reference_time, tzinfo=B3_TZ)

        st.caption(
            "A busca é sempre feita com os dados mais recentes disponíveis na "
            "brapi.dev — não existe busca histórica de volume. O corte escolhido "
            "aqui é só o rótulo salvo junto com o cache, pra você registrar a que "
            "momento este ranking se refere."
        )
        if is_market_hours(reference_dt):
            st.warning(
                "O corte selecionado cai dentro do pregão (dias úteis, ~10h–18h "
                "horário de Brasília) — o volume do dia ainda está parcial e o "
                "ranking de mais negociados pode não refletir o dia inteiro. "
                "Rode depois do fechamento (18h+) para dados completos.",
                icon="⚠️",
            )

        if st.button("🔄 Buscar dados para este corte"):
            progress_bar = st.progress(0.0, text="Buscando lista de ativos...")
            try:
                provider = BolsaiProvider(
                    bolsai_api_key=settings.bolsai_api_key,
                    brapi_token=settings.brapi_token,
                    fetch_stock_dividends=False,
                )

                def _report_progress(done: int, total: int) -> None:
                    progress_bar.progress(done / total, text=f"Buscando fundamentos... {done}/{total}")

                fresh_quotes, failed_tickers = fetch_universe_quotes(
                    provider,
                    stock_limit=int(n_stocks),
                    fund_limit=int(n_fiis),
                    brapi_token=settings.brapi_token,
                    on_progress=_report_progress,
                )
                save_quotes(fresh_quotes, reference_at=reference_dt.timestamp())
                progress_bar.empty()
                st.success(f"{len(fresh_quotes)} ativos atualizados para o corte selecionado.")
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
        st.slider("Ações — método Bazin/MDD", 2.0, 15.0, settings.target_yield_stocks * 100, 0.5) / 100
    )
    target_yield_fiis = (
        st.slider("FIIs — dividend yield", 4.0, 15.0, settings.target_yield_fiis * 100, 0.5) / 100
    )
    discount_rate = (
        st.slider("Ações — taxa de desconto (DCF)", 6.0, 20.0, settings.dcf_discount_rate * 100, 0.5) / 100
    )

    st.subheader("Filtros")
    show_all = st.checkbox(
        "Mostrar todos os ativos buscados (mesmo sem dados suficientes)", value=True
    )
    asset_class_filter = st.multiselect(
        "Classe de ativo", options=["Ação", "FII"], default=["Ação", "FII"]
    )
    min_confidence = st.slider("Confiança mínima (%)", 0, 100, 0, 10)

if source_name == "universe":
    quotes, _, _ = load_quotes()
    if not quotes:
        st.info(
            "Nenhum dado em cache ainda. Escolha o corte de referência e clique em "
            "'🔄 Buscar dados para este corte' na barra lateral."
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

scores = rank(
    quotes,
    target_yield_stocks=target_yield_stocks,
    target_yield_fiis=target_yield_fiis,
    discount_rate=discount_rate,
    include_unscored=show_all,
)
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
    # O grid interativo do Streamlit ignora o na_rep do Styler do pandas em
    # células NaN numéricas e renderiza "None" em vez de "-" (confirmado com
    # ativos sem nenhum método aplicável, via `include_unscored`) -- por
    # isso Edge/Growth Score viram string formatada aqui, depois de já
    # terem sido usadas numericamente nas métricas acima. Score precisa
    # continuar numérica pro gradiente de cor, então a cor é calculada a
    # partir dela ANTES de virar string também.
    score_numeric = df["Score"]
    score_colors = _score_gradient_colors(score_numeric, vmin=-30, vmax=30)

    display_df = df.copy()
    display_df["Edge (%)"] = display_df["Edge (%)"].map(lambda v: format_percent_br(v, signed=True))
    display_df["Score"] = display_df["Score"].map(format_number_br)
    display_df["Growth Score"] = display_df["Growth Score"].map(format_number_br)

    styled = (
        display_df.style.apply(lambda _: score_colors, subset=["Score"])
        .format({"Preço": format_currency_br, "Confiança (%)": format_percent_br})
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)

    st.caption(
        "**Edge** = desconto médio do preço em relação às estimativas de valor justo. "
        "**Confiança** = % dos métodos de valuation aplicáveis que tinham dados suficientes. "
        "**Score** = Edge × Confiança — ranking final, penalizando ativos com fundamentos incompletos. "
        "**Growth Score** = aproximação parcial do CAN SLIM (0-100), não entra no Edge/Score."
    )

with st.expander("Metodologia"):
    st.markdown(
        """
- **Ações**: Número de Graham (`sqrt(22.5 × LPA × VPA)`), método Bazin
  (`dividendos 12m ÷ yield-alvo`), DCF simplificado (lucro líquido como proxy
  de fluxo de caixa, projetado e descontado a valor presente), Modelo de
  Desconto de Dividendos/MDD (Gordon Growth: `D1 ÷ (r - g)`) e Avaliação
  Relativa (LPA × P/L mediano do setor, calculado a partir dos próprios
  ativos do lote buscado).
- **FIIs**: valor patrimonial por cota (P/VP), valor justo implícito pelo
  dividend yield (`dividendos 12m ÷ yield-alvo`) e Avaliação Relativa
  (VP/cota × P/VP mediano do setor).
- **Growth Score** (só ações): aproximação *parcial* da metodologia CAN SLIM
  (William O'Neil) — usa só os critérios calculáveis com os dados
  disponíveis (crescimento de lucro/receita, rentabilidade, alavancagem).
  Não avalia força relativa de preço, sponsorship institucional, tendência
  do mercado geral nem novos máximos de preço (exigem dados de série
  histórica que as fontes atuais não fornecem) — por isso fica **fora** do
  Edge/Score, como um sinal complementar.
- Avaliação Relativa exige pelo menos 3 ativos do mesmo setor no lote
  buscado com P/L (ações) ou P/VP (FIIs) disponível — senão fica
  indisponível pro ativo (mediana pouco confiável com amostra pequena).
- Ativos com apenas um método disponível recebem confiança reduzida, o que
  penaliza o score final — análogo a apostar menos numa linha com pouca
  informação. Com "Mostrar todos os ativos" marcado, ativos sem nenhum
  método aplicável ainda aparecem na lista (confiança 0%, Edge/Score "-"),
  em vez de serem escondidos.
- Fonte de dados **"Exemplo (offline)"** usa números fictícios para
  demonstração; não usar para decisão de investimento real.
- Fonte **"Top N+N mais negociados"** lista os ativos mais negociados da B3
  por volume (brapi.dev) e busca fundamentos na bolsai para até 100 ações +
  100 FIIs por busca — guarda em cache local, rotulado com o corte de
  referência escolhido; não refaz a busca a cada interação com a tela, e a
  busca em si é sempre com os dados mais recentes (não existe busca
  histórica de volume).
- Fonte **"bolsai"** usa a brapi.dev só para cotação e a bolsai
  (usebolsai.com) para os fundamentos (P/L, P/VP, ROE, LPA, VPA, dividend
  yield TTM já calculados) — cobre bem mais tickers que os módulos pagos da
  brapi.dev, mas o plano free da bolsai não inclui histórico de dividendos
  de ações (só de FIIs), então o método Bazin/MDD fica limitado a poucas
  ações nessa fonte.
        """
    )