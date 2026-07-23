from dataclasses import dataclass


@dataclass
class ValuationEstimate:
    """Uma estimativa de valor justo produzida por um método específico
    (ex: Graham, Bazin, P/VP). Várias estimativas por ativo alimentam o
    motor de scoring, que as combina em um único "edge" e mede a confiança
    pela cobertura de dados disponível."""

    method: str
    fair_value: float

    def edge(self, price: float) -> float:
        """Retorno percentual até o valor justo: positivo = ativo descontado
        (possível "value bet"), negativo = ativo caro."""
        return (self.fair_value - price) / price