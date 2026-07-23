from dataclasses import dataclass, field
from typing import Literal, Optional

AssetClass = Literal["stock", "fii"]


@dataclass
class AssetQuote:
    """Cotação + fundamentos de um ativo, em formato normalizado e independente
    do provider que a originou (brapi.dev, scraping, API paga futura etc.).

    `fundamentals` guarda os campos usados pelos módulos de valuation. Chaves
    esperadas por classe de ativo:

    stock: eps (LPA), book_value_per_share (VPA), dividends_12m
    fii:   book_value_per_share (VP/cota), dividends_12m
    """

    ticker: str
    name: str
    asset_class: AssetClass
    market: str  # ex: "B3", "NYSE", "XETRA" — permite expansão futura
    currency: str
    price: float
    sector: Optional[str] = None
    fundamentals: dict[str, float] = field(default_factory=dict)