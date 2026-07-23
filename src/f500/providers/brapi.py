import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import requests

from f500.models import AssetClass, AssetQuote

BASE_URL = "https://brapi.dev/api/quote"


def _first_present(d: dict[str, Any], *paths: str) -> Optional[float]:
    """Procura o primeiro valor numérico não-nulo entre vários caminhos
    possíveis no JSON (a brapi.dev espalha alguns campos entre o nível raiz
    e os módulos defaultKeyStatistics/financialData dependendo da versão)."""
    for path in paths:
        node: Any = d
        for key in path.split("."):
            if not isinstance(node, dict):
                node = None
                break
            node = node.get(key)
        if isinstance(node, (int, float)):
            return float(node)
    return None


def _dividends_12m(result: dict[str, Any]) -> Optional[float]:
    """Soma os dividendos pagos nos últimos 12 meses.

    A brapi.dev devolve o histórico completo de proventos em
    `dividendsData.cashDividends` (a API já observada retrocede até 1996 para
    tickers antigos), então é preciso filtrar por `paymentDate` aqui — somar
    o array inteiro infla o resultado em ordens de magnitude.
    """
    cash_dividends = (result.get("dividendsData") or {}).get("cashDividends") or []
    if not cash_dividends:
        return None
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=365)
    total = 0.0
    found = False
    for item in cash_dividends:
        if not isinstance(item, dict) or item.get("rate") is None:
            continue
        payment_date = item.get("paymentDate")
        if not payment_date:
            continue
        try:
            paid_at = datetime.fromisoformat(payment_date.replace("Z", "+00:00"))
        except ValueError:
            continue
        if paid_at < cutoff or paid_at > now:
            continue
        total += float(item["rate"])
        found = True
    return total if found else None


def _asset_class_for(result: dict[str, Any]) -> AssetClass:
    stock_type = (result.get("type") or "").lower()
    if stock_type == "fund" or (result.get("symbol") or "").endswith("11"):
        return "fii"
    return "stock"


class BrapiProvider:
    """Provider ao vivo baseado na API pública da brapi.dev (mercado B3).

    Requisita os módulos `defaultKeyStatistics` (VPA/bookValue, priceToBook)
    e `summaryProfile` (setor) explicitamente — sem eles a API só devolve os
    campos do nível raiz (preço, LPA, P/L), sem VPA nem setor.
    """

    def __init__(self, token: Optional[str] = None, timeout: float = 10.0):
        self.token = token or os.getenv("BRAPI_TOKEN") or None
        self.timeout = timeout

    def _fetch(self, tickers: list[str], params: dict[str, str]) -> dict[str, Any]:
        if self.token:
            params = {**params, "token": self.token}
        url = f"{BASE_URL}/{','.join(tickers)}"
        response = requests.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def get_quotes(self, tickers: list[str]) -> list[AssetQuote]:
        if not tickers:
            return []
        full_params = {
            "fundamental": "true",
            "dividends": "true",
            "modules": "defaultKeyStatistics,summaryProfile",
        }
        try:
            payload = self._fetch(tickers, full_params)
        except requests.HTTPError as exc:
            # No plano gratuito, FIIs não têm acesso a `dividends` nem ao
            # módulo `defaultKeyStatistics` (só ações têm) — a API responde
            # 403 (MODULES_NOT_AVAILABLE / FEATURE_NOT_AVAILABLE) e derrubaria
            # o lote inteiro. Refaz a chamada só com o que o plano permite
            # (preço + setor) em vez de perder o ativo por completo.
            if exc.response is None or exc.response.status_code != 403:
                raise
            reduced_params = {"fundamental": "true", "modules": "summaryProfile"}
            payload = self._fetch(tickers, reduced_params)

        quotes = []
        for result in payload.get("results", []):
            price = result.get("regularMarketPrice")
            if price is None:
                continue

            eps = _first_present(
                result, "earningsPerShare", "defaultKeyStatistics.earningsPerShare"
            )
            price_to_book = _first_present(
                result, "priceToBook", "defaultKeyStatistics.priceToBook"
            )
            book_value_per_share = _first_present(
                result, "defaultKeyStatistics.bookValue"
            )
            if book_value_per_share is None and price_to_book:
                book_value_per_share = price / price_to_book

            fundamentals = {
                k: v
                for k, v in {
                    "eps": eps,
                    "book_value_per_share": book_value_per_share,
                    "dividends_12m": _dividends_12m(result),
                }.items()
                if v is not None
            }

            quotes.append(
                AssetQuote(
                    ticker=result.get("symbol", ""),
                    name=result.get("longName") or result.get("shortName") or result.get("symbol", ""),
                    asset_class=_asset_class_for(result),
                    market="B3",
                    currency=result.get("currency", "BRL"),
                    price=float(price),
                    sector=(result.get("summaryProfile") or {}).get("sector"),
                    fundamentals=fundamentals,
                )
            )
        return quotes