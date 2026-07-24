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


def relative_pvp_fair_value(
    book_value_per_share: Optional[float], sector_median_pvp: Optional[float]
) -> Optional[float]:
    """Avaliação por múltiplos de mercado (relativa): valor justo = VP/cota ×
    P/VP mediano do setor, entre os FIIs do mesmo lote com esse dado
    disponível (ver `valuation.compute_sector_benchmarks`) -- complementa o
    método P/VP simples (que assume um "P/VP justo" fixo de 1.0) com o
    múltiplo que os pares do setor de fato vêm negociando."""
    if not book_value_per_share or book_value_per_share <= 0:
        return None
    if not sector_median_pvp or sector_median_pvp <= 0:
        return None
    return book_value_per_share * sector_median_pvp


def estimate(
    quote: AssetQuote, target_yield: float, sector_pvp_median: Optional[float] = None
) -> list[ValuationEstimate]:
    f = quote.fundamentals
    estimates = []

    pvp = pvp_fair_value(f.get("book_value_per_share"))
    if pvp is not None:
        estimates.append(ValuationEstimate("pvp", pvp))

    dy = dy_fair_value(f.get("dividends_12m"), target_yield)
    if dy is not None:
        estimates.append(ValuationEstimate("dividend_yield", dy))

    relative = relative_pvp_fair_value(f.get("book_value_per_share"), sector_pvp_median)
    if relative is not None:
        estimates.append(ValuationEstimate("relative_pvp", relative))

    return estimates