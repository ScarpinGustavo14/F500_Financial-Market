import pandas as pd


def _br_number(value: float, decimals: int) -> str:
    """Formata um número com separador de milhar '.' e decimal ',' (padrão BR)."""
    integer_part, decimal_part = f"{value:.{decimals}f}".split(".")
    sign = ""
    if integer_part.startswith("-"):
        sign = "-"
        integer_part = integer_part[1:]
    groups = []
    while len(integer_part) > 3:
        groups.insert(0, integer_part[-3:])
        integer_part = integer_part[:-3]
    groups.insert(0, integer_part)
    return f"{sign}{'.'.join(groups)},{decimal_part}"


def format_currency_br(value: float) -> str:
    """Formato contábil: R$ 1.234,56 (positivo) / (R$ 1.234,56) (negativo)."""
    if pd.isna(value):
        return "-"
    body = _br_number(abs(value), 2)
    return f"(R$ {body})" if value < 0 else f"R$ {body}"


def format_percent_br(value: float, signed: bool = False) -> str:
    if pd.isna(value):
        return "-"
    body = _br_number(abs(value), 1)
    if value < 0:
        return f"-{body}%"
    return f"+{body}%" if signed else f"{body}%"


def format_number_br(value: float, decimals: int = 2) -> str:
    if pd.isna(value):
        return "-"
    return _br_number(value, decimals)