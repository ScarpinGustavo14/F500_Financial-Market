import math
from typing import Optional

from f500.models import AssetQuote
from f500.valuation.common import ValuationEstimate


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


def estimate(quote: AssetQuote, target_yield: float) -> list[ValuationEstimate]:
    f = quote.fundamentals
    estimates = []

    graham = graham_number(f.get("eps"), f.get("book_value_per_share"))
    if graham is not None:
        estimates.append(ValuationEstimate("graham_number", graham))

    bazin = bazin_fair_value(f.get("dividends_12m"), target_yield)
    if bazin is not None:
        estimates.append(ValuationEstimate("bazin", bazin))

    return estimates