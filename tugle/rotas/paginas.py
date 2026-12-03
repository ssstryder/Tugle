"""Paginas HTML, ficheiros servidos da raiz (favicon, robots, ...) e /estado."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from tugle.config import RAIZ

router = APIRouter()

# Os ficheiros vivem na raiz do repositorio, ao lado do backend.py — nao
# dentro do pacote tugle/.
PASTA = RAIZ
FICHEIRO_FRONTEND = PASTA / "tugle.html"
FICHEIRO_INICIO = PASTA / "inicio.html"
FICHEIRO_STREAM = PASTA / "stream.html"
FICHEIRO_GUESSER = PASTA / "guesser.html"
FICHEIRO_FAVICON = PASTA / "favicon.svg"
FICHEIRO_OG_IMAGE = PASTA / "og-image.png"
FICHEIRO_ROBOTS = PASTA / "robots.txt"
FICHEIRO_SITEMAP = PASTA / "sitemap.xml"
FICHEIRO_ADS = PASTA / "ads.txt"

# ---------------------------------------------------------------- versões dos estáticos
# Cada link para /static/... no HTML leva "?v=<hash do ficheiro>". Quando um
# CSS ou JS muda num deploy, o link muda e o browser vai buscar o novo, em vez
# de juntar o HTML novo com o JS antigo que tinha em cache.
_REF_ESTATICO = re.compile(r'((?:href|src)=")(/static/[^"?#]+\.(?:css|js))(")')
_CACHE_HASH: dict[Path, tuple[float, str]] = {}
_CACHE_HTML: dict[Path, tuple[tuple, str]] = {}


def _hash_ficheiro(caminho: Path) -> str:
    try:
        mtime = caminho.stat().st_mtime
    except OSError:
        return "0"
    guardado = _CACHE_HASH.get(caminho)
    if guardado and guardado[0] == mtime:
        return guardado[1]
    resumo = hashlib.sha256(caminho.read_bytes()).hexdigest()[:10]
    _CACHE_HASH[caminho] = (mtime, resumo)
    return resumo


def html_com_versoes(ficheiro: Path) -> str:
    html = ficheiro.read_text(encoding="utf-8")
    refs = [m.group(2) for m in _REF_ESTATICO.finditer(html)]
    chave = (ficheiro.stat().st_mtime,) + tuple(_hash_ficheiro(PASTA / r.lstrip("/")) for r in refs)
    guardado = _CACHE_HTML.get(ficheiro)
    if guardado and guardado[0] == chave:
        return guardado[1]
    novo = _REF_ESTATICO.sub(
        lambda m: f"{m.group(1)}{m.group(2)}?v={_hash_ficheiro(PASTA / m.group(2).lstrip('/'))}{m.group(3)}",
        html,
    )
    _CACHE_HTML[ficheiro] = (chave, novo)
    return novo


def resposta_pagina(ficheiro: Path):
    if not ficheiro.exists():
        return {"aviso": f"coloca o {ficheiro.name} na mesma pasta do backend.py"}
    # o HTML é sempre revalidado; os estáticos podem ficar em cache à vontade
    return HTMLResponse(html_com_versoes(ficheiro), headers={"Cache-Control": "no-cache"})


@router.get("/", include_in_schema=False)
async def pagina_inicial():
    """A página de entrada, com o botão Começar."""
    return resposta_pagina(FICHEIRO_INICIO)


@router.get("/jogar", include_in_schema=False)
async def pagina_jogo():
    """O jogo em si — quem visita esta morada não configura nada."""
    return resposta_pagina(FICHEIRO_FRONTEND)


@router.get("/jogar/modo/{origem}/{decada}", include_in_schema=False)
async def pagina_jogo_modo(origem: str, decada: str):
    """Link próprio de cada modo (ex.: /jogar/modo/nacional/1990) — serve
    a mesma página do jogo; é o próprio JavaScript que lê o caminho e
    carrega o modo certo."""
    return resposta_pagina(FICHEIRO_FRONTEND)


@router.get("/adivinha", include_in_schema=False)
async def pagina_adivinha_antiga():
    """O modo chamou-se '/adivinha' durante pouco tempo. Fica o redirecionamento
    permanente para não partir links já partilhados."""
    return RedirectResponse("/guesser", status_code=301)


@router.get("/guesser", include_in_schema=False)
async def pagina_guesser():
    """Modo de jogo livre: adivinhar a música por um excerto que começa
    minúsculo e vai crescendo a cada erro."""
    return resposta_pagina(FICHEIRO_GUESSER)


@router.get("/stream", include_in_schema=False)
async def pagina_stream():
    """Versão para jogar em direto na Twitch: uma palavra de cada vez,
    com deteção de acertos no chat."""
    return resposta_pagina(FICHEIRO_STREAM)


@router.get("/favicon.svg", include_in_schema=False)
async def favicon():
    if FICHEIRO_FAVICON.exists():
        return FileResponse(FICHEIRO_FAVICON, media_type="image/svg+xml")
    raise HTTPException(404, "favicon.svg não encontrado")


@router.get("/og-image.png", include_in_schema=False)
async def og_image():
    if FICHEIRO_OG_IMAGE.exists():
        return FileResponse(FICHEIRO_OG_IMAGE, media_type="image/png")
    raise HTTPException(404, "og-image.png não encontrado")


@router.get("/robots.txt", include_in_schema=False)
async def robots():
    if FICHEIRO_ROBOTS.exists():
        return FileResponse(FICHEIRO_ROBOTS, media_type="text/plain")
    raise HTTPException(404, "robots.txt não encontrado")


@router.get("/sitemap.xml", include_in_schema=False)
async def sitemap():
    if FICHEIRO_SITEMAP.exists():
        return FileResponse(FICHEIRO_SITEMAP, media_type="application/xml")
    raise HTTPException(404, "sitemap.xml não encontrado")


@router.get("/ads.txt", include_in_schema=False)
async def ads_txt():
    if FICHEIRO_ADS.exists():
        return FileResponse(FICHEIRO_ADS, media_type="text/plain")
    raise HTTPException(404, "ads.txt não encontrado")


@router.get("/estado")
async def estado() -> dict:
    return {"servico": "Tugle", "estado": "de pé"}
