from f500.providers.universe import fetch_top_tickers, fetch_universe_quotes


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def _list_payload():
    stocks = [
        {"stock": f"S{i}4", "type": "stock", "volume": 100 - i} for i in range(10)
    ]
    funds = [
        {"stock": f"F{i}11", "type": "fund", "volume": 200 - i} for i in range(10)
    ]
    return {"stocks": stocks + funds}


def test_fetch_top_tickers_applies_independent_limits_per_class(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        return _FakeResponse(_list_payload())

    monkeypatch.setattr("f500.providers.universe.requests.get", fake_get)

    top = fetch_top_tickers(token="tok", stock_limit=3, fund_limit=5)

    assert len(top["stock"]) == 3
    assert len(top["fund"]) == 5
    # ordenado por volume decrescente
    assert top["stock"] == ["S04", "S14", "S24"]


class _FakeProvider:
    def __init__(self):
        self.calls: list[list[str]] = []

    def get_quotes(self, tickers):
        self.calls.append(list(tickers))
        return []


def test_fetch_universe_quotes_uses_stock_and_fund_limits(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        return _FakeResponse(_list_payload())

    monkeypatch.setattr("f500.providers.universe.requests.get", fake_get)

    provider = _FakeProvider()
    fetch_universe_quotes(provider, stock_limit=2, fund_limit=4, brapi_token="tok")

    all_requested = [ticker for call in provider.calls for ticker in call]
    assert len(all_requested) == 6


def test_fetch_universe_quotes_falls_back_to_provider_brapi_token(monkeypatch):
    seen_tokens = []

    def fake_get(url, params=None, timeout=None):
        seen_tokens.append((params or {}).get("token"))
        return _FakeResponse(_list_payload())

    monkeypatch.setattr("f500.providers.universe.requests.get", fake_get)

    class _ProviderWithToken(_FakeProvider):
        brapi_token = "from-provider"

    fetch_universe_quotes(_ProviderWithToken(), stock_limit=1, fund_limit=1)

    assert seen_tokens == ["from-provider"]
