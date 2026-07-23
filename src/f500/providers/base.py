from abc import ABC, abstractmethod

from f500.models import AssetQuote


class AssetProvider(ABC):
    """Interface comum para qualquer fonte de dados de mercado.

    Cada mercado (B3, NYSE, XETRA...) e cada fornecedor (brapi.dev, uma API
    paga, scraping) implementa esta interface, permitindo que o motor de
    valuation e o dashboard troquem de fonte sem mudar de código.
    """

    @abstractmethod
    def get_quotes(self, tickers: list[str]) -> list[AssetQuote]:
        """Retorna a cotação + fundamentos normalizados para os tickers pedidos.

        Tickers não encontrados na fonte são omitidos do resultado (não geram
        exceção), para que um lote com um ticker inválido não derrube o resto.
        """
        raise NotImplementedError