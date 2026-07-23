import json
import time
from pathlib import Path
from typing import Optional

from f500.models import AssetQuote

CACHE_DIR = Path(__file__).resolve().parents[2] / "cache"
CACHE_FILE = CACHE_DIR / "universe_quotes.json"


def save_quotes(quotes: list[AssetQuote], reference_at: Optional[float] = None) -> None:
    """Salva `quotes` em cache local.

    `reference_at` é o horário de corte escolhido pelo usuário (ex: "17h59 de
    ontem") -- pode ser diferente de `updated_at` (o horário real em que a
    busca rodou), já que a busca é sempre ao vivo e o corte é só um rótulo.
    Se omitido, usa o horário atual (equivalente ao comportamento anterior).
    """
    CACHE_DIR.mkdir(exist_ok=True)
    now = time.time()
    payload = {
        "updated_at": now,
        "reference_at": reference_at if reference_at is not None else now,
        "assets": [
            {
                "ticker": q.ticker,
                "name": q.name,
                "asset_class": q.asset_class,
                "market": q.market,
                "currency": q.currency,
                "price": q.price,
                "sector": q.sector,
                "fundamentals": q.fundamentals,
            }
            for q in quotes
        ],
    }
    CACHE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_quotes() -> tuple[list[AssetQuote], Optional[float], Optional[float]]:
    """Retorna (quotes, updated_at, reference_at). `reference_at` cai de volta
    para `updated_at` em caches salvos antes desse campo existir."""
    if not CACHE_FILE.exists():
        return [], None, None
    payload = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    quotes = [
        AssetQuote(
            ticker=item["ticker"],
            name=item["name"],
            asset_class=item["asset_class"],
            market=item["market"],
            currency=item["currency"],
            price=item["price"],
            sector=item.get("sector"),
            fundamentals=dict(item.get("fundamentals", {})),
        )
        for item in payload.get("assets", [])
    ]
    updated_at = payload.get("updated_at")
    reference_at = payload.get("reference_at", updated_at)
    return quotes, updated_at, reference_at