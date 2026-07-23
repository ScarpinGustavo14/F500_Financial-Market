import pytest
import requests

from f500.providers.bolsai import BolsaiProvider


class _FakeResponse:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            error = requests.HTTPError(f"{self.status_code} error")
            error.response = self
            raise error

    def json(self):
        return self._payload


def _brapi_quote_payload(symbol: str, price: float, sector: str) -> dict:
    return {"results": [{"symbol": symbol, "longName": symbol, "regularMarketPrice": price,
                          "currency": "BRL", "summaryProfile": {"sector": sector}}]}


def test_get_quotes_merges_stock_fundamentals_from_bolsai(monkeypatch):
    def fake_get(url, params=None, headers=None, timeout=None):
        if url.startswith("https://brapi.dev"):
            return _FakeResponse(200, _brapi_quote_payload("PETR4", 42.58, "Energia"))
        if url.endswith("/fundamentals/PETR4"):
            return _FakeResponse(200, {"lpa": 8.35, "vpa": 34.54, "pl": 5.1, "pvp": 1.21, "roe": 24.17})
        if url.endswith("/dividends/PETR4"):
            return _FakeResponse(403)
        raise AssertionError(f"unexpected URL {url}")

    monkeypatch.setattr("f500.providers.bolsai.requests.get", fake_get)

    provider = BolsaiProvider(bolsai_api_key="tok", brapi_token="tok")
    quotes = provider.get_quotes(["PETR4"])

    assert len(quotes) == 1
    quote = quotes[0]
    assert quote.sector == "Energia"
    assert quote.fundamentals["eps"] == pytest.approx(8.35)
    assert quote.fundamentals["book_value_per_share"] == pytest.approx(34.54)
    assert quote.fundamentals["roe"] == pytest.approx(24.17)
    # /dividends deu 403 (fora do plano) -- não deve derrubar o resto dos
    # fundamentos já obtidos com sucesso via /fundamentals.
    assert "dividends_12m" not in quote.fundamentals


def test_get_quotes_merges_fii_fundamentals_from_bolsai(monkeypatch):
    def fake_get(url, params=None, headers=None, timeout=None):
        if url.startswith("https://brapi.dev"):
            return _FakeResponse(200, _brapi_quote_payload("HGLG11", 147.8, "Fundos Imobiliários"))
        if url.endswith("/fiis/HGLG11"):
            return _FakeResponse(
                200,
                {"book_value_per_share": 166.6, "pvp": 0.89, "close_price": 147.8, "dividend_yield_ttm": 8.0},
            )
        raise AssertionError(f"unexpected URL {url}")

    monkeypatch.setattr("f500.providers.bolsai.requests.get", fake_get)

    provider = BolsaiProvider(bolsai_api_key="tok", brapi_token="tok")
    quotes = provider.get_quotes(["HGLG11"])

    assert len(quotes) == 1
    quote = quotes[0]
    assert quote.fundamentals["book_value_per_share"] == pytest.approx(166.6)
    assert quote.fundamentals["dividends_12m"] == pytest.approx(147.8 * 8.0 / 100)


def test_get_quotes_skips_ticker_with_no_brapi_price(monkeypatch):
    def fake_get(url, params=None, headers=None, timeout=None):
        return _FakeResponse(200, {"results": []})

    monkeypatch.setattr("f500.providers.bolsai.requests.get", fake_get)

    provider = BolsaiProvider(bolsai_api_key="tok", brapi_token="tok")
    assert provider.get_quotes(["DOESNOTEXIST"]) == []


def test_get_quotes_one_bad_ticker_does_not_drop_the_rest(monkeypatch):
    def fake_get(url, params=None, headers=None, timeout=None):
        if "BADTICKER" in url:
            return _FakeResponse(500, {})
        if url.startswith("https://brapi.dev"):
            return _FakeResponse(200, _brapi_quote_payload("PETR4", 42.58, "Energia"))
        if url.endswith("/fundamentals/PETR4"):
            return _FakeResponse(200, {"lpa": 8.35, "vpa": 34.54})
        if url.endswith("/dividends/PETR4"):
            return _FakeResponse(200, {"ttm_per_share": 2.85})
        raise AssertionError(f"unexpected URL {url}")

    monkeypatch.setattr("f500.providers.bolsai.requests.get", fake_get)

    provider = BolsaiProvider(bolsai_api_key="tok", brapi_token="tok")
    quotes = provider.get_quotes(["BADTICKER", "PETR4"])

    assert [q.ticker for q in quotes] == ["PETR4"]
    assert quotes[0].fundamentals["dividends_12m"] == pytest.approx(2.85)
