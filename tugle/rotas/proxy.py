"""Proxies para a Deezer e o iTunes (usados pelo editor) e o audio dos excertos."""

from __future__ import annotations

import re

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from tugle import deezer
from tugle.config import DEEZER
from tugle.db import Faixa, Sessao
from tugle.limites import exigir_chave_admin
from tugle.deezer import obter_bytes_faixa, resolver_audio

router = APIRouter()


@router.get("/deezer/{caminho:path}")
async def deezer_proxy(caminho: str, request: Request, _: None = Depends(exigir_chave_admin)):
    """Usado pelo editor para pesquisar músicas a acrescentar ao catálogo."""
    if ".." in caminho:
        raise HTTPException(400, "Caminho inválido.")
    r = await deezer.cliente.get(f"{DEEZER}/{caminho}", params=dict(request.query_params))
    return Response(r.content, media_type="application/json", status_code=r.status_code)


@router.get("/itunes")
async def itunes_proxy(request: Request, _: None = Depends(exigir_chave_admin)):
    params = {"media": "music", "entity": "song", "country": "PT", "limit": "24",
              **dict(request.query_params)}
    if not params.get("term"):
        raise HTTPException(400, "Falta o termo de pesquisa.")
    r = await deezer.cliente.get("https://itunes.apple.com/search", params=params)
    return Response(r.content, media_type="application/json", status_code=r.status_code)


@router.get("/audio/{entrada_id}")
async def audio(entrada_id: str, request: Request):
    return await responder_audio(entrada_id, request)


async def responder_audio(entrada_id: str, request: Request) -> Response:
    async with Sessao() as sessao:
        faixa = await sessao.get(Faixa, entrada_id)
    if not faixa:
        raise HTTPException(404, "Sem áudio para esta entrada.")

    try:
        url_fresca = await resolver_audio(faixa)
        conteudo = await obter_bytes_faixa(entrada_id, url_fresca)
    except httpx.HTTPError:
        raise HTTPException(502, "A Deezer não devolveu o excerto.")

    tamanho = len(conteudo)
    cabecalhos = {"Accept-Ranges": "bytes", "Cache-Control": "public, max-age=21600"}

    intervalo = request.headers.get("range")
    if intervalo:
        m = re.match(r"bytes=(\d*)-(\d*)", intervalo)
        inicio = int(m.group(1)) if m and m.group(1) else 0
        fim = min(int(m.group(2)), tamanho - 1) if m and m.group(2) else tamanho - 1
        pedaco = conteudo[inicio:fim + 1]
        cabecalhos["Content-Range"] = f"bytes {inicio}-{fim}/{tamanho}"
        cabecalhos["Content-Length"] = str(len(pedaco))
        return Response(pedaco, status_code=206, media_type="audio/mpeg", headers=cabecalhos)

    cabecalhos["Content-Length"] = str(tamanho)
    return Response(conteudo, media_type="audio/mpeg", headers=cabecalhos)
