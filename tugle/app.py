"""A app FastAPI: ciclo de vida (migracoes, cliente HTTP, puzzle inicial,
agendador da meia-noite), middlewares e inclusao das rotas."""

from __future__ import annotations

import datetime as dt
from contextlib import asynccontextmanager

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from tugle import deezer
from tugle.config import LISBOA, RAIZ
from tugle.db import engine
from tugle.migracoes import aplicar_migracoes
from tugle.puzzle import obter_ou_criar
from tugle.rotas import arquivo, catalogo, contas, guesser, jogadores, paginas, proxy, puzzles

# ---------------------------------------------------------------- ciclo de vida + agendador

agendador = AsyncIOScheduler(timezone=LISBOA)


async def tarefa_meia_noite() -> None:
    hoje = dt.datetime.now(LISBOA).date()
    try:
        await obter_ou_criar(hoje)  # nunca substitui um puzzle que já exista
    except Exception as erro:
        print(f"[tugle] falhou a geração de {hoje}: {erro}")


@asynccontextmanager
async def tempo_de_vida(app: FastAPI):
    # O cliente vive em tugle.deezer; todos o leem como deezer.cliente.
    deezer.cliente = httpx.AsyncClient(
        timeout=12,
        headers={"User-Agent": "Tugle/1.0", "Accept-Language": "pt-PT,pt;q=0.9"},
    )
    # Substitui o antigo create_all + garantir_colunas: ver tugle.migracoes.
    await aplicar_migracoes(engine)

    try:
        await obter_ou_criar(dt.datetime.now(LISBOA).date())
    except Exception as erro:
        print(f"[tugle] AVISO: não consegui montar o puzzle inicial: {erro}")
        print("[tugle] o servidor arranca na mesma — vê /catalogo/resumo para perceber porquê.")
    agendador.add_job(tarefa_meia_noite, CronTrigger(hour=0, minute=0, timezone=LISBOA))
    agendador.start()

    yield

    agendador.shutdown()
    await deezer.cliente.aclose()


app = FastAPI(title="Tugle", lifespan=tempo_de_vida)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://www.tugle.pt", "https://tugle.pt", "https://tugle.onrender.com"],
    allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["*"],
)


@app.middleware("http")
async def forcar_dominio_canonico(request: Request, chamar_seguinte):
    """Se alguém chega por 'tugle.pt' (sem www), manda para 'www.tugle.pt'.
    Sem isto, os dois domínios servem o mesmo site em paralelo, mas para o
    browser são origens diferentes — o localStorage (progresso, puzzles
    concluídos, sequência de dias) fica dividido consoante o domínio por
    onde se entrou, dando a sensação de que os dados "desaparecem"."""
    anfitriao = request.headers.get("host", "")
    if anfitriao.split(":")[0] == "tugle.pt":
        destino = request.url.replace(scheme="https", netloc="www.tugle.pt")
        return RedirectResponse(str(destino), status_code=301)
    return await chamar_seguinte(request)


@app.middleware("http")
async def cabecalhos_seguranca(request: Request, chamar_seguinte):
    resposta = await chamar_seguinte(request)
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["X-Frame-Options"] = "DENY"
    resposta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resposta


# ---------------------------------------------------------------- rotas
# A ordem reproduz a do antigo backend.py. Em particular, arquivo vem
# depois de puzzles: /puzzle/{data} apanharia /puzzle/hoje se viesse antes.

app.include_router(paginas.router)
app.include_router(puzzles.router)
app.include_router(guesser.router)
app.include_router(arquivo.router)
app.include_router(jogadores.router)
app.include_router(contas.router)
app.include_router(catalogo.router)
app.include_router(proxy.router)

# CSS e JS das paginas. Montado no fim e so em /static/..., por isso nao
# tapa nenhuma das rotas acima. check_dir=False: o servidor arranca mesmo
# que a pasta ainda nao exista.
app.mount("/static", StaticFiles(directory=RAIZ / "static", check_dir=False), name="static")
