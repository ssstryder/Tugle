"""Modo "guesser": adivinhar a musica a partir de um excerto."""

from __future__ import annotations

import random
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from tugle.artistas import eh_internacional
from tugle.db import Faixa, Sessao
from tugle.limites import limitar_guesser
from tugle.puzzle import candidatos_resposta
from tugle.texto import genero_traduzido, limpar_titulo, normalizar

router = APIRouter()


class PalpiteGuesser(BaseModel):
    id: str
    palpite: str


def _resposta_da_faixa(faixa: "Faixa") -> str:
    """O título limpo é o que conta como resposta — a mesma regra que a
    grelha usa, para as duas partes do site não discordarem."""
    return limpar_titulo(faixa.titulo)


@router.get("/guesser/nova")
async def guesser_nova(
    origem: str = "todos", decada: int | None = None, dificuldade: str = "normal",
    _: None = Depends(limitar_guesser),
) -> dict:
    """Uma faixa à sorte para adivinhar. De propósito, não devolve título,
    artista, álbum nem capa — só o id necessário para pedir o áudio. Quem
    quiser espreitar tem de o fazer de propósito; a verificação e a
    revelação são ambas do lado do servidor.

    A dificuldade escolhe de que parte do catálogo se tira a música,
    ordenada por popularidade: 'facil' só sorteia entre os grandes êxitos,
    'dificil' pode sair qualquer coisa."""
    if origem not in ("todos", "nacional", "internacional"):
        raise HTTPException(400, "origem tem de ser 'todos', 'nacional' ou 'internacional'")
    if dificuldade not in ("facil", "normal", "dificil"):
        dificuldade = "normal"
    async with Sessao() as sessao:
        candidatas = list((await sessao.execute(select(Faixa))).scalars().all())

    candidatas = [f for f in candidatas if candidatos_resposta(f)]
    if origem == "nacional":
        candidatas = [f for f in candidatas if not eh_internacional(f.artista)]
    elif origem == "internacional":
        candidatas = [f for f in candidatas if eh_internacional(f.artista)]
    if decada:
        candidatas = [f for f in candidatas if f.decada == decada]

    if not candidatas:
        raise HTTPException(422, "Não há faixas com este filtro.")

    # Fatia por popularidade. Se a popularidade ainda não estiver preenchida
    # (catálogo antigo, antes de /catalogo/popularidade correr), todas ficam
    # a zero e a ordenação não separa nada — nesse caso não se corta, para o
    # modo continuar jogável em vez de devolver sempre a mesma faixa.
    if dificuldade != "dificil" and any(f.popularidade > 0 for f in candidatas):
        candidatas.sort(key=lambda f: f.popularidade, reverse=True)
        fracao = 0.25 if dificuldade == "facil" else 0.60
        corte = max(12, int(len(candidatas) * fracao))
        candidatas = candidatas[:corte]

    escolhida = random.Random(str(uuid4())).choice(candidatas)
    return {
        "id": escolhida.id,
        "audio": f"/audio/{escolhida.id}",
        "decada": escolhida.decada,
        "genero": genero_traduzido(escolhida.genero),
        "letras": len(normalizar(_resposta_da_faixa(escolhida))),
    }


@router.post("/guesser/tentativa")
async def guesser_tentativa(
    dados: PalpiteGuesser, _: None = Depends(limitar_guesser),
) -> dict:
    """Verifica o palpite no servidor, para a resposta nunca ter de viajar
    até ao browser antes da ronda acabar."""
    async with Sessao() as sessao:
        faixa = await sessao.get(Faixa, dados.id)
    if not faixa:
        raise HTTPException(404, "Faixa desconhecida.")
    alvo = normalizar(_resposta_da_faixa(faixa))
    palpite = normalizar(dados.palpite)
    if not palpite:
        return {"certo": False}
    # aceita também o título sem o que vem depois de um travessão
    # ("Canção - Ao Vivo" conta com "Canção"), porque a Deezer não é
    # consistente e o jogador não tem como adivinhar o sufixo
    alvo_curto = normalizar(_resposta_da_faixa(faixa).split(" - ")[0])
    return {"certo": palpite in (alvo, alvo_curto)}


@router.get("/guesser/revelar/{entrada_id}")
async def guesser_revelar(
    entrada_id: str, _: None = Depends(limitar_guesser),
) -> dict:
    """Chamado quando a ronda acaba (acertou, desistiu, ou esgotou as
    fases) — só aqui é que o título sai do servidor."""
    async with Sessao() as sessao:
        faixa = await sessao.get(Faixa, entrada_id)
    if not faixa:
        raise HTTPException(404, "Faixa desconhecida.")
    return {
        "titulo": _resposta_da_faixa(faixa),
        "artista": faixa.artista,
        "album": faixa.album,
        "capa": faixa.capa,
        "decada": faixa.decada,
    }


@router.get("/guesser/titulos")
async def guesser_titulos(_: None = Depends(limitar_guesser)) -> list[dict]:
    """Lista de títulos do catálogo, para as sugestões enquanto se escreve.
    Não revela nada: são centenas de músicas e nenhuma delas está marcada
    como sendo a da ronda a decorrer."""
    async with Sessao() as sessao:
        faixas = list((await sessao.execute(select(Faixa))).scalars().all())
    vistos: set[str] = set()
    saida: list[dict] = []
    for f in faixas:
        if not candidatos_resposta(f):
            continue
        titulo = _resposta_da_faixa(f)
        chave = normalizar(titulo)
        if not chave or chave in vistos:
            continue
        vistos.add(chave)
        saida.append({"titulo": titulo, "artista": f.artista})
    saida.sort(key=lambda e: e["titulo"].lower())
    return saida
