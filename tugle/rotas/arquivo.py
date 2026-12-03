"""Arquivo de puzzles anteriores: a lista e o puzzle de um dia.

Tem de ser incluido depois de tugle.rotas.puzzles: /puzzle/{data} apanharia
/puzzle/hoje se fosse registado primeiro."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from tugle.db import PuzzleGuardado, Sessao
from tugle.puzzle import gerar_e_guardar, para_cliente, puzzle_desatualizado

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
    async with Sessao() as sessao:
        guardado = await sessao.get(PuzzleGuardado, d.isoformat())
    if not guardado:
        raise HTTPException(404, "Ainda não há puzzle guardado para esse dia.")
    conteudo = guardado.conteudo
    if puzzle_desatualizado(conteudo):
        conteudo = await gerar_e_guardar(d)
    return para_cliente(conteudo)
