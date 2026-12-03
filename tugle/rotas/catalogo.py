"""Consulta e manutencao do catalogo de faixas."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from tugle import deezer
from tugle.artistas import ARTISTAS, ARTISTAS_INTERNACIONAIS
from tugle.config import DEEZER
from tugle.texto import genero_traduzido
from tugle.db import Faixa, Sessao
from tugle.limites import exigir_chave_admin
from tugle.texto import normalizar

router = APIRouter()


@router.get("/catalogo/resumo")
async def catalogo_resumo() -> dict:
    async with Sessao() as sessao:
        todas = list((await sessao.execute(select(Faixa))).scalars().all())
    por_genero: dict[str, int] = {}
    por_artista: dict[str, int] = {}
    for f in todas:
        chave = genero_traduzido(f.genero) or "sem género"
        por_genero[chave] = por_genero.get(chave, 0) + 1
        por_artista[f.artista] = por_artista.get(f.artista, 0) + 1

    artistas_todos = set(ARTISTAS) | set(ARTISTAS_INTERNACIONAIS)
    artistas_com_faixas = {normalizar(a) for a in por_artista}
    artistas_por_explorar = sorted(
        a for a in artistas_todos if normalizar(a) not in artistas_com_faixas
    )

    return {
        "total": len(todas),
        "por_genero": por_genero,
        "por_artista": dict(sorted(por_artista.items(), key=lambda x: -x[1])),
        "artistas_com_faixas": len(por_artista),
        "artistas_por_explorar": artistas_por_explorar,
    }


@router.post("/catalogo/popularidade")
async def catalogo_popularidade(
    limite: int = 300, _: None = Depends(exigir_chave_admin),
) -> dict:
    """Vai à Deezer buscar o 'rank' das faixas que ainda não o têm.

    Só trata as que estão a zero, por isso é seguro correr várias vezes:
    cada chamada avança mais um bocado até estar tudo feito. O `limite`
    existe para não fazer centenas de pedidos à Deezer de uma vez e
    apanhar com um bloqueio."""
    async with Sessao() as sessao:
        pendentes = list((await sessao.execute(
            select(Faixa).where(Faixa.popularidade == 0).limit(limite)
        )).scalars().all())

        atualizadas, falhadas = 0, 0
        for faixa in pendentes:
            try:
                r = await deezer.cliente.get(f"{DEEZER}/track/{faixa.id}")
                rank = int((r.json() or {}).get("rank") or 0)
            except Exception:
                falhadas += 1
                continue
            if rank > 0:
                faixa.popularidade = rank
                atualizadas += 1
            else:
                falhadas += 1
        await sessao.commit()

        em_falta = len((await sessao.execute(
            select(Faixa).where(Faixa.popularidade == 0)
        )).scalars().all())

    return {
        "atualizadas": atualizadas,
        "sem_resposta": falhadas,
        "ainda_por_fazer": em_falta,
        "nota": "corre outra vez enquanto 'ainda_por_fazer' for maior que zero",
    }


@router.get("/catalogo/populares")
async def catalogo_populares(quantos: int = 30) -> list[dict]:
    """As faixas mais populares do catálogo, para veres o que o modo fácil
    vai usar antes de confiares nele."""
    async with Sessao() as sessao:
        faixas = list((await sessao.execute(
            select(Faixa).order_by(Faixa.popularidade.desc()).limit(max(1, min(200, quantos)))
        )).scalars().all())
    return [
        {"titulo": f.titulo, "artista": f.artista,
         "popularidade": f.popularidade, "decada": f.decada}
        for f in faixas
    ]


@router.post("/catalogo/limpar")
async def catalogo_limpar(artista: str | None = None, _: None = Depends(exigir_chave_admin)) -> dict:
    """Sem parâmetro: apaga faixas de artistas que já não estão em ARTISTAS.
    Com ?artista=Nome: apaga TODAS as faixas guardadas desse nome, mesmo que
    ainda esteja na lista — útil quando a Deezer confundiu com um homónimo
    (ex.: /catalogo/limpar?artista=Agir depois de corrigir o id em IDS_ARTISTA_DEEZER)."""
    async with Sessao() as sessao:
        todas = list((await sessao.execute(select(Faixa))).scalars().all())
        if artista:
            alvo = normalizar(artista)
            removidas = [f for f in todas if normalizar(f.artista) == alvo]
        else:
            artistas_atuais = {normalizar(a) for a in ARTISTAS} | {normalizar(a) for a in ARTISTAS_INTERNACIONAIS}
            removidas = [f for f in todas if normalizar(f.artista) not in artistas_atuais]
        for f in removidas:
            await sessao.delete(f)
        await sessao.commit()
    return {"removidas": len(removidas), "restantes": len(todas) - len(removidas)}
