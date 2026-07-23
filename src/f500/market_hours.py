from datetime import datetime, time
from zoneinfo import ZoneInfo

B3_TZ = ZoneInfo("America/Sao_Paulo")
MARKET_OPEN = time(10, 0)
MARKET_CLOSE = time(18, 0)


def is_market_hours(reference: datetime) -> bool:
    """Aproxima se `reference` cai dentro do pregão regular da B3 (dias úteis,
    ~10h–18h horário de Brasília). É uma heurística para avisar que o volume
    do dia ainda pode estar parcial — não é o calendário oficial de feriados
    da B3 (não considera feriados nem os leilões de abertura/fechamento).

    Datas sem timezone são tratadas como já estando em horário de Brasília
    (é o que os seletores de data/hora do dashboard produzem).
    """
    local = reference.astimezone(B3_TZ) if reference.tzinfo else reference.replace(tzinfo=B3_TZ)
    if local.weekday() >= 5:
        return False
    return MARKET_OPEN <= local.time() <= MARKET_CLOSE
