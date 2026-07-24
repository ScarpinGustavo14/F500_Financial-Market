import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    brapi_token: str | None = os.getenv("BRAPI_TOKEN") or None
    bolsai_api_key: str | None = os.getenv("BOLSAI_API_KEY") or None
    data_source: str = os.getenv("F500_DATA_SOURCE", "sample")

    # Retorno-alvo usado para o método de valuation por dividendos (Bazin/DY).
    # Pode ser sobrescrito por asset_class na chamada dos módulos de valuation.
    target_yield_stocks: float = 0.06
    target_yield_fiis: float = 0.08

    # Taxa de desconto usada no DCF (proxy de WACC/custo de capital) -- maior
    # que o target_yield_stocks porque desconta fluxo de caixa projetado, não
    # só o dividendo já pago.
    dcf_discount_rate: float = 0.12


settings = Settings()