from f500.config import settings
from f500.models import AssetQuote
from f500.valuation import fiis, stocks
from f500.valuation.common import ValuationEstimate

# Cada método usa no máximo estas duas estimativas hoje; manter em sync com
# stocks.estimate / fiis.estimate ao adicionar um novo método de valuation.
MAX_METHODS_PER_ASSET_CLASS = {"stock": 2, "fii": 2}


def estimate_for(
    quote: AssetQuote,
    target_yield_stocks: float | None = None,
    target_yield_fiis: float | None = None,
) -> list[ValuationEstimate]:
    if quote.asset_class == "stock":
        return stocks.estimate(quote, target_yield_stocks or settings.target_yield_stocks)
    if quote.asset_class == "fii":
        return fiis.estimate(quote, target_yield_fiis or settings.target_yield_fiis)
    raise ValueError(f"Classe de ativo não suportada: {quote.asset_class!r}")


__all__ = ["ValuationEstimate", "estimate_for", "MAX_METHODS_PER_ASSET_CLASS"]