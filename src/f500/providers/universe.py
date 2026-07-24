from typing import Callable, Optional, Protocol

import requests

from f500.models import AssetQuote

LIST_URL = "https://brapi.dev/api/quote/list"

# Tipos retornados pela brapi.dev para cada classe de ativo que nos interessa
# (BDRs ficam de fora por decisão de escopo: a maioria não tem fundamentos
# compatíveis com Graham/Bazin/P-VP/DY).
TRACKED_TYPES = {"stock", "fund"}


class _QuoteProvider(Protocol):
    def get_quotes(self, tickers: list[str]) -> list[AssetQuote]: ...


def fetch_top_tickers(
    token: Optional[str],
    stock_limit: int = 150,
    fund_limit: int = 150,
    timeout: float = 15.0,
) -> dict[str, list[str]]:
    """Busca a lista de ativos disponíveis na brapi.dev e devolve os tickers
    mais negociados (por volume) de cada classe rastreada, com um limite
    independente por classe (ações vs FIIs/fundos)."""
    limits = {"stock": stock_limit, "fund": fund_limit}
    params = {}
    if token:
        params["token"] = token
    response = requests.get(LIST_URL, params=params, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    items = payload.get("stocks") if isinstance(payload, dict) else payload
    items = items or []

    by_class: dict[str, list[tuple[str, float]]] = {t: [] for t in TRACKED_TYPES}
    for item in items:
        item_type = (item.get("type") or "").lower()
        if item_type not in TRACKED_TYPES:
            continue
        ticker = item.get("stock")
        volume = item.get("volume") or 0
        if not ticker or volume <= 0:
            continue
        by_class[item_type].append((ticker, volume))

    top_tickers: dict[str, list[str]] = {}
    for item_type, entries in by_class.items():
        entries.sort(key=lambda pair: pair[1], reverse=True)
        top_tickers[item_type] = [ticker for ticker, _volume in entries[: limits[item_type]]]
    return top_tickers


def fetch_universe_quotes(
    provider: _QuoteProvider,
    stock_limit: int = 150,
    fund_limit: int = 150,
    chunk_size: int = 1,
    brapi_token: Optional[str] = None,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> tuple[list[AssetQuote], list[str]]:
    """Monta a lista dos ativos mais negociados (via brapi.dev, únioca fonte
    com ranking por volume) e busca os fundamentos de cada um através de
    `provider` (BrapiProvider ou BolsaiProvider — qualquer um com
    `get_quotes(tickers)`). O plano gratuito da brapi.dev permite só 1
    ticker por requisição na listagem de cotação, então isso é sequencial e
    pode levar alguns minutos para lotes grandes.

    Um ticker que falhar (ex: delistado, erro pontual da API) não derruba o
    resto — ele só entra na lista `failed` retornada.
    """
    token = brapi_token if brapi_token is not None else getattr(provider, "brapi_token", None) or getattr(
        provider, "token", None
    )
    top_tickers = fetch_top_tickers(token, stock_limit, fund_limit)
    all_tickers = [t for tickers in top_tickers.values() for t in tickers]

    quotes: list[AssetQuote] = []
    failed: list[str] = []
    total = len(all_tickers)
    for i in range(0, total, chunk_size):
        chunk = all_tickers[i : i + chunk_size]
        try:
            quotes.extend(provider.get_quotes(chunk))
        except Exception:
            failed.extend(chunk)
        if on_progress:
            on_progress(min(i + chunk_size, total), total)
    return quotes, failed
