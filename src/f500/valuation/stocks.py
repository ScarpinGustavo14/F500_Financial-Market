import math
from typing import Optional

from f500.models import AssetQuote
from f500.valuation.common import ValuationEstimate

# Crescimento não é usado sem limite em nenhuma fórmula abaixo: CAGRs de 5
# anos vindos da bolsai às vezes vêm bem altos (ex: recuperação de lucro
# após ano ruim) e extrapolar isso por 5-10 anos numa DCF/DDM produziria
# valores absurdos. Esses tetos são uma âncora de sanidade, não uma previsão.
_MAX_GROWTH_RATE = 0.25
_MIN_GROWTH_RATE = -0.25


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(value, high))


def graham_number(eps: Optional[float], book_value_per_share: Optional[float]) -> Optional[float]:
    """Número de Graham: sqrt(22.5 * LPA * VPA). 22.5 = P/L máx. de 15 x P/VP
    máx. de 1.5 defendidos por Benjamin Graham para uma ação defensiva."""
    if not eps or not book_value_per_share or eps <= 0 or book_value_per_share <= 0:
        return None
    return math.sqrt(22.5 * eps * book_value_per_share)


def bazin_fair_value(dividends_12m: Optional[float], target_yield: float) -> Optional[float]:
    """Método Bazin: preço justo = dividendos dos últimos 12 meses / yield
    mínimo exigido pelo investidor."""
    if not dividends_12m or dividends_12m <= 0 or target_yield <= 0:
        return None
    return dividends_12m / target_yield


def dcf_fair_value(
    net_income: Optional[float],
    shares_outstanding: Optional[float],
    growth_rate: Optional[float],
    discount_rate: float,
    projection_years: int = 5,
    terminal_growth: float = 0.04,
) -> Optional[float]:
    """Fluxo de Caixa Descontado simplificado: usa o lucro líquido (TTM) como
    proxy de fluxo de caixa livre -- as fontes disponíveis não trazem capex
    nem depreciação separados para montar um FCF "de verdade". Projeta
    `projection_years` anos a `growth_rate` (limitado a
    [-25%, +25%] ao ano) e soma um valor terminal pelo modelo de Gordon,
    descontando tudo a `discount_rate`. Heurística, não uma DCF completa
    com projeção de balanço -- mesmo espírito de âncora de valor do
    Graham/Bazin, não uma previsão precisa.
    """
    if not net_income or net_income <= 0 or not shares_outstanding or shares_outstanding <= 0:
        return None
    if discount_rate <= terminal_growth:
        return None

    g = 0.0 if growth_rate is None else _clamp(growth_rate, _MIN_GROWTH_RATE, _MAX_GROWTH_RATE)

    present_value = 0.0
    cash_flow = net_income
    for year in range(1, projection_years + 1):
        cash_flow *= 1 + g
        present_value += cash_flow / (1 + discount_rate) ** year

    terminal_value = cash_flow * (1 + terminal_growth) / (discount_rate - terminal_growth)
    present_value += terminal_value / (1 + discount_rate) ** projection_years

    return present_value / shares_outstanding


def ddm_fair_value(
    dividends_12m: Optional[float], growth_rate: Optional[float], required_return: float
) -> Optional[float]:
    """Modelo de Desconto de Dividendos (Gordon Growth): valor justo =
    D1 / (r - g), onde D1 é o dividendo esperado do próximo ano (dividendos
    12m ajustados pelo crescimento estimado) e r é o retorno mínimo exigido.
    g é limitado a ficar sempre abaixo de r, pra evitar denominador zero ou
    negativo explodindo o resultado."""
    if not dividends_12m or dividends_12m <= 0 or required_return <= 0:
        return None
    g = 0.0 if growth_rate is None else _clamp(growth_rate, _MIN_GROWTH_RATE, _MAX_GROWTH_RATE)
    g = min(g, required_return - 0.01)
    if required_return <= g:
        return None
    next_dividend = dividends_12m * (1 + g)
    return next_dividend / (required_return - g)


def relative_pl_fair_value(eps: Optional[float], sector_median_pl: Optional[float]) -> Optional[float]:
    """Avaliação por múltiplos de mercado (relativa): valor justo = LPA × P/L
    mediano do setor, entre os ativos do mesmo lote com esse dado disponível
    (ver `valuation.compute_sector_benchmarks`) -- não é um múltiplo fixo
    arbitrário, é calculado a partir dos pares do próprio setor na busca
    atual."""
    if not eps or eps <= 0 or not sector_median_pl or sector_median_pl <= 0:
        return None
    return eps * sector_median_pl


def canslim_growth_score(fundamentals: dict[str, float]) -> Optional[float]:
    """Score de crescimento 0-100 inspirado em parte da metodologia CAN SLIM
    (William O'Neil) -- NÃO é o CAN SLIM completo. Usa só os critérios
    calculáveis com os dados disponíveis (bolsai): crescimento anual de
    lucro e receita (aproxima o "A"), rentabilidade (ROE/ROIC/margem líquida,
    como sinal de qualidade do crescimento) e alavancagem (Dívida/Patrimônio,
    menor é melhor). NÃO avalia força relativa de preço vs. mercado ("L"),
    sponsorship institucional ("I"), tendência do mercado geral ("M") nem
    novos produtos/máximos de preço ("N"/parte do "C") -- essas exigiriam
    dados de série histórica de preço e composição acionária que as fontes
    atuais não fornecem. Retorna None se menos de 3 dos 6 critérios abaixo
    tiverem dado disponível.
    """

    def _scaled(value: Optional[float], low: float, high: float) -> Optional[float]:
        if value is None:
            return None
        if high == low:
            return None
        return _clamp((value - low) / (high - low), 0.0, 1.0)

    criteria = [
        _scaled(fundamentals.get("earnings_growth_5y"), 0.0, 25.0),
        _scaled(fundamentals.get("revenue_growth_5y"), 0.0, 15.0),
        _scaled(fundamentals.get("roe"), 0.0, 20.0),
        _scaled(fundamentals.get("roic"), 0.0, 15.0),
        _scaled(fundamentals.get("net_margin"), 0.0, 15.0),
        _scaled(fundamentals.get("debt_equity"), 3.0, 0.5),  # invertido: menor é melhor
    ]
    available = [c for c in criteria if c is not None]
    if len(available) < 3:
        return None
    return sum(available) / len(available) * 100


def estimate(
    quote: AssetQuote,
    target_yield: float,
    discount_rate: float = 0.12,
    sector_pl_median: Optional[float] = None,
) -> list[ValuationEstimate]:
    f = quote.fundamentals
    estimates = []

    graham = graham_number(f.get("eps"), f.get("book_value_per_share"))
    if graham is not None:
        estimates.append(ValuationEstimate("graham_number", graham))

    bazin = bazin_fair_value(f.get("dividends_12m"), target_yield)
    if bazin is not None:
        estimates.append(ValuationEstimate("bazin", bazin))

    earnings_growth = f.get("earnings_growth_5y")
    growth_fraction = earnings_growth / 100 if earnings_growth is not None else None

    dcf = dcf_fair_value(f.get("net_income"), f.get("shares_outstanding"), growth_fraction, discount_rate)
    if dcf is not None:
        estimates.append(ValuationEstimate("dcf", dcf))

    ddm = ddm_fair_value(f.get("dividends_12m"), growth_fraction, target_yield)
    if ddm is not None:
        estimates.append(ValuationEstimate("ddm", ddm))

    relative = relative_pl_fair_value(f.get("eps"), sector_pl_median)
    if relative is not None:
        estimates.append(ValuationEstimate("relative_pl", relative))

    return estimates
