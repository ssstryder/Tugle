"""Puzzle de hoje (normal e por modo), stream e opcoes de modo."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from tugle.config import LISBOA
from tugle.db import Faixa, Sessao
from tugle.limites import exigir_chave_admin, limitar_puzzle_stream
from tugle.puzzle import (
    candidatos_resposta, gerar_e_guardar, montar_lista_stream, obter_ou_criar,
    obter_ou_criar_modo, para_cliente,
)

router = APIRouter()


@router.post("/puzzle/hoje/regenerar")
async def regenerar_hoje(_: None = Depends(exigir_chave_admin)) -> dict:
    """Força uma nova montagem do puzzle de hoje, mesmo que já exista uma
    guardada — útil sempre que o gerador de pistas ou o algoritmo melhora
    e queres que o dia de hoje reflita isso."""
    hoje = dt.datetime.now(LISBOA).date()
    return para_cliente(await gerar_e_guardar(hoje))


@router.get("/puzzle/hoje")
async def puzzle_hoje() -> dict:
    return para_cliente(await obter_ou_criar(dt.datetime.now(LISBOA).date()))


@router.get("/puzzle/hoje/modo/{origem}/{decada}")
async def puzzle_hoje_modo(origem: str, decada: str) -> dict:
    """Puzzle diário de um modo (origem e/ou década) — um só por dia,
    partilhado por toda a gente que escolher essa combinação, tal como o
    puzzle de hoje normal (mas filtrado). Nunca gerado na hora: se ainda
    não existir, é criado agora e fica gravado para o resto do dia.
    `decada` é 'todas' ou um ano tipo 1990."""
    if origem not in ("todos", "nacional", "internacional"):
        raise HTTPException(400, "origem tem de ser 'todos', 'nacional' ou 'internacional'")
    decada_int: int | None = None
    if decada != "todas":
        try:
            decada_int = int(decada)
        except ValueError:
            raise HTTPException(400, "década tem de ser 'todas' ou um ano tipo 1990")
    try:
        puzzle = await obter_ou_criar_modo(dt.datetime.now(LISBOA).date(), origem, decada_int)
    except RuntimeError as erro:
        raise HTTPException(422, str(erro))
    return para_cliente(puzzle)


@router.get("/puzzle/stream")
async def puzzle_stream(
    origem: str = "todos", decada: int | None = None, quantidade: int = 16,
    _: None = Depends(limitar_puzzle_stream),
) -> dict:
    """Só para a página de stream — gerado na hora, sempre um jogo
    diferente, nunca gravado. `quantidade` fica sempre entre 10 e 30."""
    if origem not in ("todos", "nacional", "internacional"):
        raise HTTPException(400, "origem tem de ser 'todos', 'nacional' ou 'internacional'")
    quantidade = max(10, min(30, quantidade))
    try:
        entradas = await montar_lista_stream(origem, decada, quantidade)
    except RuntimeError as erro:
        raise HTTPException(422, str(erro))
    if len(entradas) < 6:
        raise HTTPException(422, "Não consegui montar entradas suficientes com este filtro.")
    return {"entradas": [{**e, "audio": f"/audio/{e['id']}"} for e in entradas]}


@router.get("/opcoes-modo")
async def opcoes_modo(desde: int = 1990, min_faixas: int = 0) -> dict:
    """Géneros e décadas que existem mesmo no catálogo, para o seletor de
    modos nunca oferecer uma combinação que dá zero resultados.

    `desde` continua a ser 1990 por omissão porque é isso que o seletor do
    jogo principal espera: uma grelha precisa de muitas faixas da mesma
    década para se montar, e as décadas antigas não têm catálogo para isso.
    O Guesser, que só precisa de uma música de cada vez, pede desde=1900.
    `min_faixas` esconde décadas com meia dúzia de faixas, que dariam
    repetição constante."""
    async with Sessao() as sessao:
        generos = (await sessao.execute(select(Faixa.genero))).scalars().all()
        faixas = list((await sessao.execute(select(Faixa))).scalars().all())

    contagem: dict[int, int] = {}
    for f in faixas:
        if f.decada and f.decada >= desde and candidatos_resposta(f):
            contagem[f.decada] = contagem.get(f.decada, 0) + 1

    return {
        "generos": sorted({g for g in generos if g}),
        "decadas": sorted(d for d, n in contagem.items() if n >= min_faixas),
        "contagem_decadas": {str(d): n for d, n in sorted(contagem.items())},
    }
