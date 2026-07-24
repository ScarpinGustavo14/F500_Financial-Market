import statistics
from typing import Optional

from f500.config import settings
from f500.models import AssetQuote
from f500.valuation import fiis, stocks
from f500.valuation.common import ValuationEstimate

# Cada método usa no máximo estas estimativas hoje; manter em sync com
# stocks.estimate / fiis.estimate ao adicionar um novo método de valuation.
# stock: Graham, Bazin, DCF, DDM, Relativo (P/L setorial)
# fii:   P/VP, DY-implícito, Relativo (P/VP setorial)
MAX_METHODS_PER_ASSET_CLASS = {"stock": 5, "fii": 3}

# Mediana de setor com menos de 3 ativos no lote não é confiável o
# suficiente pra virar uma âncora de valor relativo -- nesses casos a
# avaliação por múltiplos fica indisponível pro ativo (mesma lógica de
# "sem dado suficiente" das outras estimativas).
MIN_SECTOR_SAMPLE = 3


def compute_sector_benchmarks(quotes: list[AssetQuote]) -> dict[tuple[str, str], float]:
    """Mediana de P/L (ações) e P/VP (FIIs) por (classe de ativo, setor),
    calculada só a partir dos ativos do próprio lote buscado -- não é um
    benchmark de mercado fixo. Setor ausente cai no bucket "Geral" da
    classe. Usada pelo método "Avaliação por Múltiplos de Mercado".
    """
    buckets: dict[tuple[str, str], list[float]] = {}
    for q in quotes:
        metric_key = "pl" if q.asset_class == "stock" else "pvp"
        value = q.fundamentals.get(metric_key)
        if value is None or value <= 0:
            continue
        key = (q.asset_class, q.sector or "Geral")
        buckets.setdefault(key, []).append(value)

    return {
        key: statistics.median(values)
        for key, values in buckets.items()
        if len(values) >= MIN_SECTOR_SAMPLE
    }


def estimate_for(
    quote: AssetQuote,
    target_yield_stocks: float | None = None,
    target_yield_fiis: float | None = None,
    discount_rate: float | None = None,
    sector_benchmarks: Optional[dict[tuple[str, str], float]] = None,
) -> list[ValuationEstimate]:
    sector_benchmarks = sector_benchmarks or {}
    sector_median = sector_benchmarks.get((quote.asset_class, quote.sector or "Geral"))

    if quote.asset_class == "stock":
        return stocks.estimate(
            quote,
            target_yield_stocks or settings.target_yield_stocks,
            discount_rate if discount_rate is not None else settings.dcf_discount_rate,
            sector_median,
        )
    if quote.asset_class == "fii":
        return fiis.estimate(quote, target_yield_fiis or settings.target_yield_fiis, sector_median)
    raise ValueError(f"Classe de ativo não suportada: {quote.asset_class!r}")


__all__ = [
    "ValuationEstimate",
    "estimate_for",
    "compute_sector_benchmarks",
    "MAX_METHODS_PER_ASSET_CLASS",
    "MIN_SECTOR_SAMPLE",
]
