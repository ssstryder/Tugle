"""Datas festivas e temas do dia (Natal, Ano Novo, Pascoa, Carnaval)."""

from __future__ import annotations

import datetime as dt


# Datas festivas: se não houver faixas suficientes desse tema nesse dia,
# cai-se sozinho no catálogo normal — nunca bloqueia a geração do puzzle.
ARTISTAS_FADO = {
    "Amália Rodrigues", "Mariza", "Carminho", "Ana Moura",
    "Gisela João", "Cuca Roseta", "Raquel Tavares", "Sara Correia",
}
ARTISTAS_PIMBA = {
    "Quim Barreiros", "Tony Carreira", "Emanuel", "Ana Malhoa", "Marco Paulo",
}

# datas fixas: (mês, dia) -> (nome do tema, artistas)
DATAS_FESTIVAS_FIXAS: dict[tuple[int, int], tuple[str, set[str]]] = {
    (12, 24): ("Véspera de Natal", ARTISTAS_FADO),
    (12, 25): ("Natal", ARTISTAS_FADO),
    (1, 1): ("Ano Novo", ARTISTAS_PIMBA),
}


def calcular_pascoa(ano: int) -> dt.date:
    """Domingo de Páscoa desse ano (algoritmo de Meeus/Jones/Butcher)."""
    a = ano % 19
    b = ano // 100
    c = ano % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(ano, mes, dia)


def tema_do_dia(data: dt.date) -> tuple[str, set[str]] | None:
    fixa = DATAS_FESTIVAS_FIXAS.get((data.month, data.day))
    if fixa:
        return fixa
    if data == calcular_pascoa(data.year):
        return ("Páscoa", ARTISTAS_PIMBA)
    carnaval = calcular_pascoa(data.year) - dt.timedelta(days=47)
    if data == carnaval:
        return ("Carnaval", ARTISTAS_PIMBA)
    return None
