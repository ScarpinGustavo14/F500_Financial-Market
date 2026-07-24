import os
from typing import Any, Optional

import requests

from f500.models import AssetQuote
from f500.providers.brapi import BASE_URL as BRAPI_BASE_URL
from f500.providers.brapi import _asset_class_for

BOLSAI_BASE_URL = "https://api.usebolsai.com/api/v1"


class BolsaiProvider:
    """Provider híbrido: cotação/classificação vêm da brapi.dev (grátis, sem
    módulos pagos) e os fundamentos (P/L, P/VP, ROE, LPA, VPA, dividend yield
    TTM) vêm da bolsai (usebolsai.com), que já entrega os indicadores
    calculados em vez de exigir parsing de demonstrações financeiras cruas.

    A bolsai usa endpoints e formatos de resposta diferentes para ações
    (`/fundamentals/{ticker}` + `/dividends/{ticker}`) e FIIs (`/fiis/{ticker}`,
    que já inclui P/VP e dividend yield TTM num único payload).
    """

    def __init__(
        self,
        bolsai_api_key: Optional[str] = None,
        brapi_token: Optional[str] = None,
        timeout: float = 10.0,
        fetch_stock_dividends: bool = True,
    ):
        self.bolsai_api_key = bolsai_api_key or os.getenv("BOLSAI_API_KEY") or None
        self.brapi_token = brapi_token or os.getenv("BRAPI_TOKEN") or None
        self.timeout = timeout
        # /dividends/{ticker} da bolsai é exclusivo do plano Pro pra ações
        # (403 no free, testado em vários tickers) -- cada tentativa ainda
        # consome 1 requisição da cota de 200/dia mesmo falhando. Buscas em
        # lote grande (universo) devem desligar isso pra não desperdiçar
        # cota; buscas manuais pequenas deixam ligado (vale tentar).
        self.fetch_stock_dividends = fetch_stock_dividends

    def _brapi_quote(self, ticker: str) -> Optional[dict[str, Any]]:
        # modules=summaryProfile é liberado no plano free da brapi.dev (ao
        # contrário de defaultKeyStatistics/dividends) -- pedimos só isso pra
        # ter Setor, já que os demais fundamentos vêm da bolsai.
        params = {"modules": "summaryProfile"}
        if self.brapi_token:
            params["token"] = self.brapi_token
        response = requests.get(f"{BRAPI_BASE_URL}/{ticker}", params=params, timeout=self.timeout)
        response.raise_for_status()
        results = response.json().get("results", [])
        return results[0] if results else None

    def _bolsai_get(self, path: str) -> Optional[dict[str, Any]]:
        headers = {"X-API-Key": self.bolsai_api_key} if self.bolsai_api_key else {}
        response = requests.get(f"{BOLSAI_BASE_URL}{path}", headers=headers, timeout=self.timeout)
        if response.status_code in (403, 404):
            # 404 = ticker sem dados; 403 = endpoint fora do plano da chave
            # (ex: /dividends é exclusivo do plano Pro). Em ambos os casos
            # tratamos como "sem dado disponível" em vez de derrubar o resto
            # dos fundamentos já obtidos com sucesso para o mesmo ticker.
            return None
        response.raise_for_status()
        return response.json()

    def _stock_fundamentals(self, ticker: str) -> dict[str, float]:
        fundamentals: dict[str, float] = {}

        data = self._bolsai_get(f"/fundamentals/{ticker}")
        if data:
            if data.get("lpa") is not None:
                fundamentals["eps"] = float(data["lpa"])
            if data.get("vpa") is not None:
                fundamentals["book_value_per_share"] = float(data["vpa"])
            for key in ("pl", "pvp", "roe"):
                if data.get(key) is not None:
                    fundamentals[key] = float(data[key])
            # Campos extras usados pelos métodos DCF e CAN SLIM (parcial):
            # net_income + shares_outstanding dão o FCF por ação (proxy) do
            # DCF; os demais alimentam o growth score.
            for bolsai_key, fundamentals_key in (
                ("net_income", "net_income"),
                ("shares_outstanding", "shares_outstanding"),
                ("cagr_earnings_5y", "earnings_growth_5y"),
                ("cagr_revenue_5y", "revenue_growth_5y"),
                ("roic", "roic"),
                ("net_margin", "net_margin"),
                ("debt_equity", "debt_equity"),
            ):
                if data.get(bolsai_key) is not None:
                    fundamentals[fundamentals_key] = float(data[bolsai_key])

        if self.fetch_stock_dividends:
            try:
                dividends = self._bolsai_get(f"/dividends/{ticker}")
            except requests.HTTPError:
                dividends = None
            if dividends and dividends.get("ttm_per_share") is not None:
                fundamentals["dividends_12m"] = float(dividends["ttm_per_share"])

        return fundamentals

    def _fii_fundamentals(self, ticker: str) -> dict[str, float]:
        fundamentals: dict[str, float] = {}

        data = self._bolsai_get(f"/fiis/{ticker}")
        if data:
            if data.get("book_value_per_share") is not None:
                fundamentals["book_value_per_share"] = float(data["book_value_per_share"])
            if data.get("pvp") is not None:
                fundamentals["pvp"] = float(data["pvp"])
            close_price = data.get("close_price")
            dy_ttm = data.get("dividend_yield_ttm")
            if close_price is not None and dy_ttm is not None:
                # dividend_yield_ttm vem em % (ex: 8.74) -- converte pra R$/cota
                # pra alimentar o mesmo método Bazin/DY usado pra ações.
                fundamentals["dividends_12m"] = float(close_price) * float(dy_ttm) / 100

        return fundamentals

    def get_quotes(self, tickers: list[str]) -> list[AssetQuote]:
        quotes = []
        for ticker in tickers:
            try:
                result = self._brapi_quote(ticker)
            except requests.HTTPError:
                continue
            if result is None:
                continue
            price = result.get("regularMarketPrice")
            if price is None:
                continue

            symbol = result.get("symbol", ticker)
            asset_class = _asset_class_for(result)
            try:
                fundamentals = (
                    self._fii_fundamentals(symbol)
                    if asset_class == "fii"
                    else self._stock_fundamentals(symbol)
                )
            except requests.HTTPError:
                fundamentals = {}

            quotes.append(
                AssetQuote(
                    ticker=symbol,
                    name=result.get("longName") or result.get("shortName") or symbol,
                    asset_class=asset_class,
                    market="B3",
                    currency=result.get("currency", "BRL"),
                    price=float(price),
                    sector=(result.get("summaryProfile") or {}).get("sector"),
                    fundamentals=fundamentals,
                )
            )
        return quotes
