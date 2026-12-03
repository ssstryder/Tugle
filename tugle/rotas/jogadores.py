"""Estatisticas publicas de jogador (por codigo) e amizades entre codigos."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select

from tugle.db import Amizade, Jogador, Sessao
from tugle.limites import limitar_jogador

router = APIRouter()


class DadosJogador(BaseModel):
    nome: str = "Jogador"
    total: int = 0
    sem_ajuda: int = 0
    streak: int = 0


@router.post("/jogador/{codigo}")
async def guardar_jogador(codigo: str, dados: DadosJogador, _: None = Depends(limitar_jogador)) -> dict:
    codigo = codigo.strip().upper()
    if not (4 <= len(codigo) <= 12) or not codigo.isalnum():
        raise HTTPException(400, "Código inválido — usa entre 4 e 12 letras/números.")
    nome = (dados.nome or "Jogador").strip()[:24] or "Jogador"
    async with Sessao() as sessao:
        jogador = await sessao.get(Jogador, codigo)
        if not jogador:
            jogador = Jogador(codigo=codigo)
            sessao.add(jogador)
        jogador.nome = nome
        jogador.total = max(0, dados.total)
        jogador.sem_ajuda = max(0, dados.sem_ajuda)
        jogador.streak = max(0, dados.streak)
        jogador.atualizado_em = dt.datetime.now(dt.timezone.utc).isoformat()
        await sessao.commit()
    return {"ok": True}


@router.get("/jogador/{codigo}")
async def obter_jogador(codigo: str, _: None = Depends(limitar_jogador)) -> dict:
    codigo = codigo.strip().upper()
    async with Sessao() as sessao:
        jogador = await sessao.get(Jogador, codigo)
    if not jogador:
        raise HTTPException(404, "Não existe nenhum jogador com este código.")
    return {
        "codigo": jogador.codigo,
        "nome": jogador.nome,
        "total": jogador.total,
        "sem_ajuda": jogador.sem_ajuda,
        "streak": jogador.streak,
    }


# ------------------------------------------------------------- amizades

def _validar_codigo(codigo: str) -> str:
    codigo = (codigo or "").strip().upper()
    if not (4 <= len(codigo) <= 12) or not codigo.isalnum():
        raise HTTPException(400, "Código inválido — usa entre 4 e 12 letras/números.")
    return codigo


class DadosAmizade(BaseModel):
    codigo: str
    amigo: str


@router.post("/amizade")
async def criar_amizade(dados: DadosAmizade, _: None = Depends(limitar_jogador)) -> dict:
    """Cria as duas direcções de uma vez. Quem adiciona passa a aparecer
    na lista de quem foi adicionado, e vice-versa."""
    codigo = _validar_codigo(dados.codigo)
    amigo = _validar_codigo(dados.amigo)
    if codigo == amigo:
        raise HTTPException(400, "Esse é o teu próprio código.")
    agora = dt.datetime.now(dt.timezone.utc).isoformat()
    async with Sessao() as sessao:
        # o outro jogador tem de existir; o próprio é criado se ainda não existir,
        # para nunca ficar uma amizade a apontar para um código sem linha
        if not await sessao.get(Jogador, amigo):
            raise HTTPException(404, "Não existe nenhum jogador com este código.")
        if not await sessao.get(Jogador, codigo):
            sessao.add(Jogador(codigo=codigo, atualizado_em=agora))
        for a, b in ((codigo, amigo), (amigo, codigo)):
            if not await sessao.get(Amizade, (a, b)):
                sessao.add(Amizade(codigo=a, amigo=b, criada_em=agora))
        await sessao.commit()
    return {"ok": True}


@router.delete("/amizade")
async def apagar_amizade(dados: DadosAmizade, _: None = Depends(limitar_jogador)) -> dict:
    """Apaga as duas direcções — se um remove o outro, deixam de se ver
    mutuamente. É o preço de a lista ser simétrica."""
    codigo = _validar_codigo(dados.codigo)
    amigo = _validar_codigo(dados.amigo)
    async with Sessao() as sessao:
        await sessao.execute(
            delete(Amizade).where(
                Amizade.codigo.in_([codigo, amigo]),
                Amizade.amigo.in_([codigo, amigo]),
            )
        )
        await sessao.commit()
    return {"ok": True}


@router.get("/amizade/{codigo}")
async def listar_amizades(codigo: str, _: None = Depends(limitar_jogador)) -> list[dict]:
    """A lista de amigos já com as estatísticas de cada um, para o
    cliente só precisar de um pedido em vez de um por amigo."""
    codigo = _validar_codigo(codigo)
    async with Sessao() as sessao:
        resultado = await sessao.execute(
            select(Amizade.amigo).where(Amizade.codigo == codigo)
        )
        codigos = list(resultado.scalars().all())
        if not codigos:
            return []
        resultado = await sessao.execute(
            select(Jogador).where(Jogador.codigo.in_(codigos))
        )
        jogadores = {j.codigo: j for j in resultado.scalars().all()}
    return [
        {
            "codigo": c,
            "nome": jogadores[c].nome if c in jogadores else c,
            "total": jogadores[c].total if c in jogadores else 0,
            "sem_ajuda": jogadores[c].sem_ajuda if c in jogadores else 0,
            "streak": jogadores[c].streak if c in jogadores else 0,
        }
        for c in codigos
    ]
