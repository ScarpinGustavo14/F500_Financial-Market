import json
from pathlib import Path
from typing import Optional

from f500.models import AssetQuote

DEFAULT_DATA_PATH = Path(__file__).resolve().parents[3] / "data" / "sample_assets.json"


class SampleProvider:
    """Provider offline com dados fictícios, usado para desenvolvimento, testes
    e demonstração do dashboard sem depender de acesso à internet."""

    def __init__(self, data_path: Optional[Path] = None):
        self.data_path = data_path or DEFAULT_DATA_PATH

    def _load_all(self) -> list[AssetQuote]:
        raw = json.loads(self.data_path.read_text(encoding="utf-8"))
        return [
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
            for item in raw["assets"]
        ]

    def get_quotes(self, tickers: list[str]) -> list[AssetQuote]:
        all_quotes = self._load_all()
        if not tickers:
            return all_quotes
        wanted = {t.upper() for t in tickers}
        return [q for q in all_quotes if q.ticker.upper() in wanted]