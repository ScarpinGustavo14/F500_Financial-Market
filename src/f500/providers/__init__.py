from .base import AssetProvider
from .bolsai import BolsaiProvider
from .brapi import BrapiProvider
from .sample import SampleProvider

PROVIDERS: dict[str, type[AssetProvider]] = {
    "brapi": BrapiProvider,
    "bolsai": BolsaiProvider,
    "sample": SampleProvider,
}


def get_provider(name: str, **kwargs) -> AssetProvider:
    try:
        provider_cls = PROVIDERS[name]
    except KeyError as exc:
        raise ValueError(
            f"Provider desconhecido: {name!r}. Opções: {sorted(PROVIDERS)}"
        ) from exc
    return provider_cls(**kwargs)


__all__ = ["AssetProvider", "BolsaiProvider", "BrapiProvider", "SampleProvider", "get_provider"]