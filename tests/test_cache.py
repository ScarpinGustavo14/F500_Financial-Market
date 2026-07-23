from f500 import cache
from f500.models import AssetQuote


def _quote() -> AssetQuote:
    return AssetQuote(
        ticker="PETR4",
        name="Petrobras",
        asset_class="stock",
        market="B3",
        currency="BRL",
        price=42.58,
        sector="Energia",
        fundamentals={"eps": 8.35},
    )


def test_save_and_load_round_trip_with_explicit_reference_at(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(cache, "CACHE_FILE", tmp_path / "universe_quotes.json")

    cache.save_quotes([_quote()], reference_at=1700000000.0)
    quotes, updated_at, reference_at = cache.load_quotes()

    assert len(quotes) == 1
    assert quotes[0].ticker == "PETR4"
    assert reference_at == 1700000000.0
    assert updated_at is not None
    assert updated_at != reference_at


def test_save_without_reference_at_defaults_to_updated_at(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(cache, "CACHE_FILE", tmp_path / "universe_quotes.json")

    cache.save_quotes([_quote()])
    _, updated_at, reference_at = cache.load_quotes()

    assert reference_at == updated_at


def test_load_quotes_without_cache_file_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(cache, "CACHE_FILE", tmp_path / "does_not_exist.json")

    quotes, updated_at, reference_at = cache.load_quotes()

    assert quotes == []
    assert updated_at is None
    assert reference_at is None


def test_load_quotes_falls_back_to_updated_at_for_old_cache_format(tmp_path, monkeypatch):
    cache_file = tmp_path / "universe_quotes.json"
    cache_file.write_text(
        '{"updated_at": 1700000000.0, "assets": []}', encoding="utf-8"
    )
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(cache, "CACHE_FILE", cache_file)

    _, updated_at, reference_at = cache.load_quotes()

    assert updated_at == 1700000000.0
    assert reference_at == 1700000000.0
