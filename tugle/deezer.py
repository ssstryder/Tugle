"""Tudo o que fala com a Deezer: exploracao de artistas, crescimento do
catalogo e audio dos excertos.

O cliente HTTP (`cliente`) e criado no arranque da app (ver tugle.app) e
guardado aqui. Fora deste modulo, usa-o sempre como `deezer.cliente` — um
`from tugle.deezer import cliente` apanhava o valor None de antes do
arranque e nunca via o cliente verdadeiro."""

from __future__ import annotations

import datetime as dt

import httpx
from sqlalchemy import select

from tugle.artistas import IDS_ARTISTA_DEEZER, MUSICAS_CONHECIDAS, artistas_do_dia, todos_os_artistas
from tugle.config import DEEZER
from tugle.db import Faixa, Sessao
from tugle.texto import genero_traduzido, limpar_titulo, normalizar

FRACAO_MINIMA_EXITO = 0.25  # fração do rank do maior êxito do artista para uma faixa entrar


cliente: httpx.AsyncClient | None = None


async def explorar_artista(artista: str) -> list[dict]:
    """Até 6 faixas com excerto disponível para um artista."""
    id_conhecido = IDS_ARTISTA_DEEZER.get(artista)
    if id_conhecido:
        artista_id = id_conhecido
    else:
        try:
            r = await cliente.get(f"{DEEZER}/search/artist", params={"q": artista, "limit": 5})
            achados = (r.json() or {}).get("data") or []
        except Exception as erro:
            print(f"[tugle]   {artista}: falhou a pesquisa de artista ({erro})")
            return []
        if not achados:
            print(f"[tugle]   {artista}: a Deezer não encontrou este artista")
            return []
        # A Deezer às vezes devolve um homónimo em vez do artista certo
        # (ex.: pesquisar "Ana" pode encontrar um artista qualquer chamado
        # Ana, nada a ver com o que queremos) — só aceitamos se o nome
        # devolvido bater certo com o que pedimos, letra por letra depois
        # de normalizado. Sem correspondência exata, mais vale não ter
        # faixas nenhumas do que ter faixas do artista errado.
        alvo = normalizar(artista)
        correspondencia = next(
            (a for a in achados if normalizar(a.get("name", "")) == alvo), None
        )
        if not correspondencia:
            nomes = ", ".join(a.get("name", "?") for a in achados[:3])
            print(f"[tugle]   {artista}: a Deezer só encontrou homónimos diferentes ({nomes}) — a ignorar")
            return []
        artista_id = correspondencia["id"]

    def para_entrada(faixa: dict) -> dict:
        return {
            "id": str(faixa["id"]),
            "titulo": limpar_titulo(faixa.get("title_short") or faixa.get("title", "")),
            "artista": faixa.get("artist", {}).get("name", artista),
            "album": faixa.get("album", {}).get("title", ""),
            "album_id": faixa.get("album", {}).get("id"),
            "capa": faixa.get("album", {}).get("cover_medium", ""),
            "audio": faixa["preview"],
            "popularidade": int(faixa.get("rank") or 0),
        }

    faixas: list[dict] = []
    ids_vistos: set[int] = set()

    # Prioridade 1: músicas confirmadas como famosas por pesquisa externa
    # — vamos buscar especificamente essas à Deezer (só para o áudio),
    # em vez de confiar na ordenação interna dela.
    for titulo in MUSICAS_CONHECIDAS.get(artista, []):
        try:
            r = await cliente.get(f"{DEEZER}/search/track", params={
                "q": f'artist:"{artista}" track:"{titulo}"', "limit": 1,
            })
            achadas = (r.json() or {}).get("data") or []
        except Exception:
            continue
        if not achadas or not achadas[0].get("preview"):
            continue
        # A pesquisa acima é por nome, e o nome pode ser ambíguo (ver o caso
        # T-Rex/T. Rex). Já sabemos qual é o artista certo — o id — por isso
        # confirmamos que a faixa é mesmo dele antes de a aceitar.
        id_da_faixa = (achadas[0].get("artist") or {}).get("id")
        if id_da_faixa is not None and str(id_da_faixa) != str(artista_id):
            print(f"[tugle]   {artista}: '{titulo}' pertence a outro artista com nome parecido — a ignorar")
            continue
        if achadas[0]["id"] in ids_vistos:
            continue
        ids_vistos.add(achadas[0]["id"])
        faixas.append(para_entrada(achadas[0]))
        if len(faixas) >= 6:
            return faixas

    # Prioridade 2: completar (ou, se não houver lista curada, usar
    # exclusivamente) com o "top tracks" da Deezer.
    try:
        r = await cliente.get(f"{DEEZER}/artist/{artista_id}/top", params={"limit": 20})
        topo = (r.json() or {}).get("data") or []
    except Exception as erro:
        print(f"[tugle]   {artista}: falhou a lista de faixas ({erro})")
        return faixas

    # Só os êxitos: a Deezer devolve as faixas por ordem de popularidade, e
    # ficam as que têm pelo menos um quarto do "rank" do maior êxito. Um
    # artista grande dá várias; um mais pequeno só as que se conhecem.
    maior = max((int(f.get("rank") or 0) for f in topo), default=0)
    minimo_rank = maior * FRACAO_MINIMA_EXITO
    titulos_vistos = {normalizar(limpar_titulo(f.get("titulo", ""))) for f in faixas}
    for faixa in topo:
        if int(faixa.get("rank") or 0) < minimo_rank:
            continue
        # só faixas em que é o artista principal (nas participações a
        # resposta "quem canta?" seria outra pessoa) e sem títulos repetidos
        if normalizar((faixa.get("artist") or {}).get("name", "")) != normalizar(artista):
            continue
        chave_titulo = normalizar(limpar_titulo(faixa.get("title", "")))
        if chave_titulo in titulos_vistos:
            continue
        titulos_vistos.add(chave_titulo)
        if not faixa.get("preview") or faixa["id"] in ids_vistos:
            continue
        ids_vistos.add(faixa["id"])
        faixas.append(para_entrada(faixa))
        if len(faixas) >= 6:
            break
    if not faixas:
        print(f"[tugle]   {artista}: encontrado, mas nenhuma faixa tem excerto (preview vazio)")
    return faixas


async def genero_e_decada(album_id) -> tuple[str, int | None]:
    if not album_id:
        return "", None
    try:
        r = await cliente.get(f"{DEEZER}/album/{album_id}")
        d = r.json() or {}
        genero = ((d.get("genres") or {}).get("data") or [{}])[0].get("name", "")
        lancamento = d.get("release_date", "") or ""
        decada = int(lancamento[:3] + "0") if len(lancamento) >= 4 and lancamento[:4].isdigit() else None
        return genero_traduzido(genero) or "", decada
    except Exception:
        return "", None


async def garantir_catalogo(minimo: int, limite_por_chamada: int = 25) -> None:
    """Faz o catálogo crescer até ao mínimo, mas nunca explora mais que
    `limite_por_chamada` artistas de uma vez — sem este limite, quando o
    catálogo precisa de crescer muito (ex.: logo a seguir à meia-noite),
    esta função pode demorar minutos e o pedido que a disparou (o
    /puzzle/hoje de alguém) acaba por desistir a meio, dando um erro
    mesmo que o trabalho continue a acontecer por trás. Com o limite,
    cada chamada é rápida — o catálogo cresce um pouco de cada vez que
    é preciso, em vez de tudo de uma só vez."""
    async with Sessao() as sessao:
        total = len((await sessao.execute(select(Faixa.id))).all())
        presentes = {normalizar(a) for a in (await sessao.execute(select(Faixa.artista).distinct())).scalars()}
        # artistas acabados de acrescentar à lista entram mesmo com o
        # catálogo já acima do mínimo (senão nunca seriam explorados)
        em_falta = [a for a in todos_os_artistas() if normalizar(a) not in presentes]
        if total >= minimo and not em_falta:
            return

        print(f"[tugle] catálogo tem {total} faixas, a construir até {minimo} (até {limite_por_chamada} artistas nesta chamada)…")
        explorados = 0
        ordem = em_falta + [a for a in artistas_do_dia(dt.date.today(), len(todos_os_artistas()), todos_os_artistas())
                            if a not in em_falta]
        for artista in ordem:
            if explorados >= limite_por_chamada or (total >= minimo and artista not in em_falta):
                break
            explorados += 1
            novas = await explorar_artista(artista)
            adicionadas = 0
            for f in novas:
                if await sessao.get(Faixa, f["id"]):
                    continue
                genero, decada = await genero_e_decada(f.get("album_id"))
                sessao.add(Faixa(
                    id=f["id"], titulo=f["titulo"], artista=f["artista"],
                    album=f.get("album", ""), capa=f["capa"], audio_origem=f["audio"],
                    genero=genero, decada=decada,
                    popularidade=f.get("popularidade", 0),
                    adicionada_em=dt.date.today().isoformat(), ultima_utilizacao=None,
                ))
                total += 1
                adicionadas += 1
            if adicionadas:
                print(f"[tugle]   {artista}: +{adicionadas} faixas (total {total})")
            await sessao.commit()
        print(f"[tugle] catálogo final: {total} faixas")


FaixasEmMemoria: dict[str, bytes] = {}


async def resolver_audio(faixa: "Faixa") -> str:
    """O link de preview da Deezer expira ao fim de algum tempo. Em vez de
    confiar no que ficou guardado no catálogo, pede sempre um link fresco
    pelo id da faixa (esse nunca muda) antes de servir o áudio."""
    try:
        r = await cliente.get(f"{DEEZER}/track/{faixa.id}")
        preview = (r.json() or {}).get("preview")
        if preview:
            return preview
    except Exception:
        pass
    return faixa.audio_origem  # recurso: usa o que estava guardado


async def obter_bytes_faixa(entrada_id: str, url: str) -> bytes:
    if entrada_id in FaixasEmMemoria:
        return FaixasEmMemoria[entrada_id]
    resposta = await cliente.get(url)
    resposta.raise_for_status()
    conteudo = resposta.content
    FaixasEmMemoria[entrada_id] = conteudo
    if len(FaixasEmMemoria) > 400:
        FaixasEmMemoria.pop(next(iter(FaixasEmMemoria)))
    return conteudo
