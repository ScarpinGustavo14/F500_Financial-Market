from f500.providers import get_provider
from f500.providers.sample import SampleProvider


def test_get_provider_returns_sample_instance():
    provider = get_provider("sample")
    assert isinstance(provider, SampleProvider)


def test_sample_provider_returns_all_assets_when_no_tickers_given():
    provider = get_provider("sample")
    quotes = provider.get_quotes([])
    assert len(quotes) >= 10
    asset_classes = {q.asset_class for q in quotes}
    assert asset_classes == {"stock", "fii"}


def test_sample_provider_filters_by_ticker_case_insensitive():
    provider = get_provider("sample")
    quotes = provider.get_quotes(["petr4", "MXRF11", "does-not-exist"])
    tickers = {q.ticker for q in quotes}
    assert tickers == {"PETR4", "MXRF11"}