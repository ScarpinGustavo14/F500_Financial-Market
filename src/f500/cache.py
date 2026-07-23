import json
import time
from pathlib import Path
from typing import Optional

from f500.models import AssetQuote

CACHE_DIR = Path(__file__).resolve().parents[2] / "cache"
CACHE_FILE = CACHE_DIR / "universe_quotes.json"


def save_quotes(quotes: list[AssetQuote]) -> None:
    CACHE_DIR.mkdir(exist_ok=True)
    payload = {
        "updated_at": time.time(),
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


def load_quotes() -> tuple[list[AssetQuote], Optional[float]]:
    if not CACHE_FILE.exists():
        return [], None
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
    return quotes, payload.get("updated_at")