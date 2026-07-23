from datetime import datetime

import pytest

from f500.market_hours import is_market_hours


@pytest.mark.parametrize(
    "when,expected",
    [
        (datetime(2026, 7, 22, 14, 0), True),  # quarta-feira, meio do pregão
        (datetime(2026, 7, 22, 10, 0), True),  # abertura (limite inferior)
        (datetime(2026, 7, 22, 18, 0), True),  # fechamento (limite superior)
        (datetime(2026, 7, 22, 9, 59), False),  # antes da abertura
        (datetime(2026, 7, 22, 18, 1), False),  # depois do fechamento
        (datetime(2026, 7, 25, 14, 0), False),  # sábado
        (datetime(2026, 7, 26, 14, 0), False),  # domingo
    ],
)
def test_is_market_hours(when, expected):
    assert is_market_hours(when) is expected
