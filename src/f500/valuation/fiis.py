from typing import Optional

from f500.models import AssetQuote
from f500.valuation.common import ValuationEstimate


def pvp_fair_value(book_value_per_share: Optional[float]) -> Optional[float]:
    """Valor patrimonial por cota como âncora de valor justo: historicamente
    FIIs saudáveis tendem a negociar perto do VP (P/VP ~ 1)."""
    if not book_value_per_share or book_value_per_share <= 0:
        return None
    return book_value_per_share


def dy_fair_value(dividends_12m: Optional[float], target_yield: float) -> Optional[float]:
    """Preço justo = dividendos dos últimos 12 meses / yield mínimo exigido."""
    if not dividends_12m or dividends_12m <= 0 or target_yield <= 0:
        return None
    return dividends_12m / target_yield


def estimate(quote: AssetQuote, target_yield: float) -> list[ValuationEstimate]:
    f = quote.fundamentals
    estimates = []

    pvp = pvp_fair_value(f.get("book_value_per_share"))
    if pvp is not None:
        estimates.append(ValuationEstimate("pvp", pvp))

    dy = dy_fair_value(f.get("dividends_12m"), target_yield)
    if dy is not None:
        estimates.append(ValuationEstimate("dividend_yield", dy))

    return estimates