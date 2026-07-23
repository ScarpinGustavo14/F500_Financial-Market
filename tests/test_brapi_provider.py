from datetime import datetime, timedelta, timezone

import pytest
import requests

from f500.providers.brapi import BrapiProvider, _dividends_12m


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def test_dividends_12m_ignores_entries_older_than_a_year():
    now = datetime.now(timezone.utc)
    result = {
        "dividendsData": {
            "cashDividends": [
                {"rate": 1.0, "paymentDate": _iso(now - timedelta(days=30))},
                {"rate": 2.0, "paymentDate": _iso(now - timedelta(days=400))},
                {"rate": 0.5, "paymentDate": _iso(now - timedelta(days=4000))},
            ]
        }
    }
    assert _dividends_12m(result) == pytest.approx(1.0)


def test_dividends_12m_ignores_future_payment_dates():
    now = datetime.now(timezone.utc)
    result = {
        "dividendsData": {
            "cashDividends": [
                {"rate": 1.0, "paymentDate": _iso(now - timedelta(days=10))},
                {"rate": 5.0, "paymentDate": _iso(now + timedelta(days=30))},
            ]
        }
    }
    assert _dividends_12m(result) == pytest.approx(1.0)


def test_dividends_12m_returns_none_when_no_recent_entries():
    now = datetime.now(timezone.utc)
    result = {
        "dividendsData": {
            "cashDividends": [{"rate": 3.0, "paymentDate": _iso(now - timedelta(days=4000))}]
        }
    }
    assert _dividends_12m(result) is None


def test_dividends_12m_returns_none_without_data():
    assert _dividends_12m({}) is None


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            error = requests.HTTPError(f"{self.status_code} error")
            error.response = self
            raise error

    def json(self):
        return self._payload


def test_get_quotes_parses_full_response(monkeypatch):
    payload = {
        "results": [
            {
                "symbol": "PETR4",
                "longName": "Petroleo Brasileiro SA Pfd",
                "type": "stock",
                "currency": "BRL",
                "regularMarketPrice": 42.58,
                "earningsPerShare": 8.35,
                "summaryProfile": {"sector": "Energia"},
                "defaultKeyStatistics": {"bookValue": 34.54, "priceToBook": 1.21},
                "dividendsData": {"cashDividends": []},
            }
        ]
    }
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append(params)
        return _FakeResponse(200, payload)

    monkeypatch.setattr("f500.providers.brapi.requests.get", fake_get)

    provider = BrapiProvider(token="tok")
    quotes = provider.get_quotes(["PETR4"])

    assert len(quotes) == 1
    quote = quotes[0]
    assert quote.sector == "Energia"
    assert quote.fundamentals["book_value_per_share"] == pytest.approx(34.54)
    assert len(calls) == 1
    assert calls[0]["modules"] == "defaultKeyStatistics,summaryProfile"


def test_get_quotes_falls_back_when_modules_not_available(monkeypatch):
    reduced_payload = {
        "results": [
            {
                "symbol": "MXRF11",
                "longName": "Maxi Renda FII",
                "type": "fund",
                "currency": "BRL",
                "regularMarketPrice": 9.68,
                "summaryProfile": {"sector": "Fundos Imobiliários"},
            }
        ]
    }
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append(dict(params))
        if "defaultKeyStatistics" in params.get("modules", ""):
            return _FakeResponse(403, {"error": True, "code": "MODULES_NOT_AVAILABLE"})
        return _FakeResponse(200, reduced_payload)

    monkeypatch.setattr("f500.providers.brapi.requests.get", fake_get)

    provider = BrapiProvider(token="tok")
    quotes = provider.get_quotes(["MXRF11"])

    assert len(quotes) == 1
    quote = quotes[0]
    assert quote.ticker == "MXRF11"
    assert quote.sector == "Fundos Imobiliários"
    assert quote.fundamentals == {}
    assert len(calls) == 2
    assert "dividends" not in calls[1]


def test_get_quotes_reraises_non_403_errors(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        return _FakeResponse(500, {"error": True})

    monkeypatch.setattr("f500.providers.brapi.requests.get", fake_get)

    provider = BrapiProvider(token="tok")
    with pytest.raises(requests.HTTPError):
        provider.get_quotes(["PETR4"])
