"""Paginas HTML, ficheiros servidos da raiz (favicon, robots, ...) e /estado."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse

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


@router.get("/", include_in_schema=False)
async def pagina_inicial():
    """A página de entrada, com o botão Começar."""
    if FICHEIRO_INICIO.exists():
        return FileResponse(FICHEIRO_INICIO, media_type="text/html")
    return {"aviso": "coloca o inicio.html na mesma pasta do backend.py"}


@router.get("/jogar", include_in_schema=False)
async def pagina_jogo():
    """O jogo em si — quem visita esta morada não configura nada."""
    if FICHEIRO_FRONTEND.exists():
        return FileResponse(FICHEIRO_FRONTEND, media_type="text/html")
    return {"aviso": "coloca o tugle.html na mesma pasta do backend.py"}


@router.get("/jogar/modo/{origem}/{decada}", include_in_schema=False)
async def pagina_jogo_modo(origem: str, decada: str):
    """Link próprio de cada modo (ex.: /jogar/modo/nacional/1990) — serve
    a mesma página do jogo; é o próprio JavaScript que lê o caminho e
    carrega o modo certo."""
    if FICHEIRO_FRONTEND.exists():
        return FileResponse(FICHEIRO_FRONTEND, media_type="text/html")
    return {"aviso": "coloca o tugle.html na mesma pasta do backend.py"}


@router.get("/adivinha", include_in_schema=False)
async def pagina_adivinha_antiga():
    """O modo chamou-se '/adivinha' durante pouco tempo. Fica o redirecionamento
    permanente para não partir links já partilhados."""
    return RedirectResponse("/guesser", status_code=301)


@router.get("/guesser", include_in_schema=False)
async def pagina_guesser():
    """Modo de jogo livre: adivinhar a música por um excerto que começa
    minúsculo e vai crescendo a cada erro."""
    if FICHEIRO_GUESSER.exists():
        return FileResponse(FICHEIRO_GUESSER, media_type="text/html")
    return {"aviso": "coloca o guesser.html na mesma pasta do backend.py"}


@router.get("/stream", include_in_schema=False)
async def pagina_stream():
    """Versão para jogar em direto na Twitch: uma palavra de cada vez,
    com deteção de acertos no chat."""
    if FICHEIRO_STREAM.exists():
        return FileResponse(FICHEIRO_STREAM, media_type="text/html")
    return {"aviso": "coloca o stream.html na mesma pasta do backend.py"}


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
