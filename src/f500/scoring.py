from dataclasses import dataclass
from typing import Optional

from f500.models import AssetQuote
from f500.valuation import (
    MAX_METHODS_PER_ASSET_CLASS,
    ValuationEstimate,
    compute_sector_benchmarks,
    estimate_for,
)
from f500.valuation.stocks import canslim_growth_score


@dataclass
class AssetScore:
    quote: AssetQuote
    estimates: list[ValuationEstimate]
    composite_edge: float
    confidence: float
    score: float
    # Score de crescimento 0-100 (aproximação parcial do CAN SLIM, só para
    # ações) -- deliberadamente FORA do composite_edge/score: não é uma
    # estimativa de valor justo, é um sinal complementar de qualidade do
    # crescimento. None quando não há dados suficientes ou o ativo é FII.
    growth_score: Optional[float] = None


def _growth_score_for(quote: AssetQuote) -> Optional[float]:
    if quote.asset_class != "stock":
        return None
    return canslim_growth_score(quote.fundamentals)


def score_asset(
    quote: AssetQuote,
    target_yield_stocks: float | None = None,
    target_yield_fiis: float | None = None,
    discount_rate: float | None = None,
    sector_benchmarks: Optional[dict[tuple[str, str], float]] = None,
) -> AssetScore | None:
    """Combina as estimativas de valor justo disponíveis num único "score",
    no espírito de +EV em apostas esportivas: `composite_edge` é o desconto
    médio do preço em relação ao valor justo, e `confidence` penaliza ativos
    com poucos dados fundamentalistas disponíveis (equivalente a apostar
    menos numa linha com informação incompleta). Retorna None se nenhum
    método de valuation de valor justo se aplica -- use `rank(...,
    include_unscored=True)` se quiser ver esses ativos mesmo assim."""
    estimates = estimate_for(
        quote, target_yield_stocks, target_yield_fiis, discount_rate, sector_benchmarks
    )
    if not estimates:
        return None

    edges = [e.edge(quote.price) for e in estimates]
    composite_edge = sum(edges) / len(edges)
    max_methods = MAX_METHODS_PER_ASSET_CLASS.get(quote.asset_class, len(estimates))
    confidence = min(len(estimates) / max_methods, 1.0)
    score = composite_edge * confidence

    return AssetScore(
        quote=quote,
        estimates=estimates,
        composite_edge=composite_edge,
        confidence=confidence,
        score=score,
        growth_score=_growth_score_for(quote),
    )


def _unscored_placeholder(quote: AssetQuote) -> AssetScore:
    nan = float("nan")
    return AssetScore(
        quote=quote,
        estimates=[],
        composite_edge=nan,
        confidence=0.0,
        score=nan,
        growth_score=_growth_score_for(quote),
    )


def rank(
    quotes: list[AssetQuote],
    target_yield_stocks: float | None = None,
    target_yield_fiis: float | None = None,
    discount_rate: float | None = None,
    include_unscored: bool = False,
) -> list[AssetScore]:
    """Ranqueia `quotes` por score descendente. Com `include_unscored=True`,
    ativos sem nenhum método de valuation aplicável (dados insuficientes)
    aparecem no fim da lista em vez de serem omitidos -- útil pra ver a
    cobertura real de uma busca em lote, não só os "value bets"."""
    sector_benchmarks = compute_sector_benchmarks(quotes)

    scored: list[AssetScore] = []
    unscored: list[AssetScore] = []
    for quote in quotes:
        result = score_asset(
            quote, target_yield_stocks, target_yield_fiis, discount_rate, sector_benchmarks
        )
        if result is not None:
            scored.append(result)
        elif include_unscored:
            unscored.append(_unscored_placeholder(quote))

    scored.sort(key=lambda s: s.score, reverse=True)
    unscored.sort(key=lambda s: (s.quote.asset_class, s.quote.ticker))
    return scored + unscored
