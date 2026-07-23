from dataclasses import dataclass

from f500.models import AssetQuote
from f500.valuation import MAX_METHODS_PER_ASSET_CLASS, ValuationEstimate, estimate_for


@dataclass
class AssetScore:
    quote: AssetQuote
    estimates: list[ValuationEstimate]
    composite_edge: float
    confidence: float
    score: float


def score_asset(
    quote: AssetQuote,
    target_yield_stocks: float | None = None,
    target_yield_fiis: float | None = None,
) -> AssetScore | None:
    """Combina as estimativas de valor justo disponíveis num único "score",
    no espírito de +EV em apostas esportivas: `composite_edge` é o desconto
    médio do preço em relação ao valor justo, e `confidence` penaliza ativos
    com poucos dados fundamentalistas disponíveis (equivalente a apostar
    menos numa linha com informação incompleta)."""
    estimates = estimate_for(quote, target_yield_stocks, target_yield_fiis)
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
    )


def rank(
    quotes: list[AssetQuote],
    target_yield_stocks: float | None = None,
    target_yield_fiis: float | None = None,
) -> list[AssetScore]:
    scores = [
        s
        for s in (score_asset(q, target_yield_stocks, target_yield_fiis) for q in quotes)
        if s is not None
    ]
    return sorted(scores, key=lambda s: s.score, reverse=True)