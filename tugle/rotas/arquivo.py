"""Arquivo de puzzles anteriores: a lista e o puzzle de um dia.

Tem de ser incluido depois de tugle.rotas.puzzles: /puzzle/{data} apanharia
/puzzle/hoje se fosse registado primeiro."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from tugle.db import PuzzleGuardado, Sessao
from tugle.config import LISBOA
from tugle.puzzle import obter_ou_criar, para_cliente, puzzle_guardado

router = APIRouter()


@router.get("/puzzles")
async def lista_puzzles(limite: int = 90) -> list[dict]:
    async with Sessao() as sessao:
        resultado = await sessao.execute(
            select(PuzzleGuardado.data).order_by(PuzzleGuardado.data.desc())
        )
        datas = [r[0] for r in resultado.all()]
    itens = []
    for d in datas:
        try:
            data_obj = dt.date.fromisoformat(d)
        except ValueError:
            continue  # id de um modo (ex.: "2026-08-21--nacional--1990") — não é um dia de calendário, não entra no Arquivo
        itens.append({"data": d, "nome": f"Tugle de {data_obj.strftime('%d/%m/%Y')}"})
        if len(itens) >= limite:
            break
    return itens


@router.get("/puzzle/{data}")
async def puzzle_por_data(data: str) -> dict:
    try:
        d = dt.date.fromisoformat(data)
    except ValueError:
        raise HTTPException(400, "Data inválida, usa AAAA-MM-DD.")
    if d == dt.datetime.now(LISBOA).date():
        return para_cliente(await obter_ou_criar(d))
    # dias passados nunca são regenerados: quem os jogou tem de continuar a
    # ver exatamente o mesmo puzzle (e as músicas não voltam atrás no tempo)
    conteudo = await puzzle_guardado(d.isoformat())
    if not conteudo:
        raise HTTPException(404, "Ainda não há puzzle guardado para esse dia.")
    return para_cliente(conteudo)
