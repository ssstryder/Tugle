"""Montagem dos puzzles: o diario, os modos (origem/decada) e a lista do
stream, mais a gravacao e a deteccao de puzzles desatualizados."""

from __future__ import annotations

import asyncio
import datetime as dt
import random
from uuid import uuid4

from sqlalchemy import select

from tugle.artistas import ARTISTAS, eh_internacional
from tugle.calendario import tema_do_dia
from tugle.config import DIAS_ATE_REPETIR, ENTRADAS_POR_PUZZLE, INICIO_EXCERTO_SEGUNDOS, TAMANHO_MINIMO_CATALOGO
from tugle.db import Faixa, PuzzleGuardado, Sessao
from tugle.deezer import garantir_catalogo
from tugle.grelha import gerar_grelha
from tugle.texto import eh_stopword, genero_traduzido, limpar_titulo, normalizar


TIPOS_PISTA = ("titulo", "artista", "palavra")


def _contem(a: str, b: str) -> bool:
    """Uma resposta normalizada contém (ou está contida noutra) — ANA vs ANAMOURA."""
    return bool(a and b) and (a in b or b in a)


def candidatos_resposta(faixa: "Faixa") -> list[tuple[str, str, str]]:
    """Hipóteses (resposta, pista, tipo) para esta música. Cada pista dá
    sempre informação útil (artista, década, género, álbum ou o resto do
    título) e nunca contém a própria resposta."""
    titulo = limpar_titulo((faixa.titulo or "").strip())
    artista = (faixa.artista or "").strip()
    album = limpar_titulo((getattr(faixa, "album", None) or "").strip())
    decada = faixa.decada
    genero = genero_traduzido(faixa.genero) or None
    if normalizar(album) == normalizar(titulo):
        album = ""
    candidatos: list[tuple[str, str, str]] = []

    def cabe(palavra: str, minimo: int = 3) -> bool:
        return minimo <= len(normalizar(palavra)) <= 14

    def junta(resposta: str, frases: list[str], tipo: str) -> None:
        chave = normalizar(resposta)
        for f in frases:
            if chave not in normalizar(f):  # pista nunca revela a resposta
                candidatos.append((resposta, f, tipo))

    if cabe(titulo) and artista:
        frases = [f"Uma música de {artista}."]
        if decada:
            frases.append(f"Música de {artista}, dos anos {decada}.")
        if genero:
            frases.append(f"Um tema de {genero}, de {artista}.")
        if album:
            frases.append(f"De {artista}, do álbum “{album}”.")
        junta(titulo, frases, "titulo")

    if cabe(artista) and titulo:
        frases = [f"Quem canta “{titulo}”?"]
        if decada:
            frases.append(f"“{titulo}”, dos anos {decada}. Quem canta?")
        if genero:
            frases.append(f"Um tema de {genero} chamado “{titulo}”. Quem o canta?")
        if album:
            frases.append(f"Do álbum “{album}”, com “{titulo}”. De quem é?")
        junta(artista, frases, "artista")

    palavras = titulo.split()
    if len(palavras) > 1:
        def boa(p: str) -> bool:
            return cabe(p, 4) and not eh_stopword(p)
        primeira, ultima = palavras[0], palavras[-1]
        if boa(primeira):
            resto = " ".join(palavras[1:])
            junta(primeira, [f"Como começa “___ {resto}”, de {artista}?"], "palavra")
        if normalizar(ultima) != normalizar(primeira) and boa(ultima):
            resto = " ".join(palavras[:-1])
            junta(ultima, [f"Como termina “{resto} ___”, de {artista}?"], "palavra")

    return candidatos


def escolher_entrada(faixa: "Faixa", semente: str, usados: set[str],
                     tipos: dict[str, int] | None = None) -> tuple[str, str] | None:
    """(resposta, pista) escolhidos de forma estável. Evita respostas já
    usadas no puzzle (ou contidas numa delas) e, se receber o contador
    `tipos`, prefere o tipo de pista menos usado até agora, para variar."""
    candidatos = candidatos_resposta(faixa)
    if not candidatos:
        return None
    ordem = candidatos[:]
    random.Random(semente + faixa.id).shuffle(ordem)
    if tipos is not None:
        ordem.sort(key=lambda c: tipos.get(c[2], 0))  # sort estável: mantém o baralhar
    for resposta, pista, tipo in ordem:
        chave = normalizar(resposta)
        if any(_contem(chave, u) for u in usados):
            continue
        usados.add(chave)
        if tipos is not None:
            tipos[tipo] = tipos.get(tipo, 0) + 1
        return (resposta, pista)
    return None


async def montar_puzzle(data: dt.date) -> dict:
    await garantir_catalogo(TAMANHO_MINIMO_CATALOGO)

    limite = (data - dt.timedelta(days=DIAS_ATE_REPETIR)).isoformat()
    async with Sessao() as sessao:
        resultado = await sessao.execute(
            select(Faixa).where(
                (Faixa.ultima_utilizacao.is_(None)) | (Faixa.ultima_utilizacao < limite)
                | (Faixa.ultima_utilizacao == data.isoformat())  # regenerar o mesmo dia dá o mesmo puzzle
            )
        )
        candidatas = list(resultado.scalars().all())

    # descarta só se NENHUMA hipótese de resposta servir (título, artista,
    # ou uma palavra isolada de qualquer um dos dois — ver candidatos_resposta)
    candidatas = [f for f in candidatas if candidatos_resposta(f)]

    # ignora sempre quem já não está na lista ARTISTAS — evita que alguém
    # removido continue a aparecer só porque ficou guardado no catálogo
    artistas_atuais = {normalizar(a) for a in ARTISTAS}
    candidatas = [f for f in candidatas if normalizar(f.artista) in artistas_atuais]

    tema_hoje = tema_do_dia(data)
    nome_tema = None
    if tema_hoje:
        nome_tema, artistas_tema = tema_hoje
        tematicas = [f for f in candidatas if f.artista in artistas_tema]
        if len(tematicas) >= 6:
            candidatas = tematicas
        else:
            nome_tema = None  # não havia o suficiente — segue o catálogo normal, sem tema

    if len(candidatas) < 6:
        raise RuntimeError(
            f"O catálogo só tem {len(candidatas)} faixas por usar (título entre 3 e 14 "
            "letras — precisa de pelo menos 6. Olha para o terminal do servidor: as linhas "
            "'[tugle] ...' dizem porque é que a exploração de artistas na Deezer não "
            "trouxe faixas suficientes."
        )

    aleatorio = random.Random(data.isoformat())
    candidatas = baralhar_por_popularidade(candidatas, aleatorio)[:ENTRADAS_POR_PUZZLE]

    entradas = []
    respostas_usadas: set[str] = set()
    tipos_usados: dict[str, int] = {}
    for f in candidatas:
        escolha = escolher_entrada(f, data.isoformat(), respostas_usadas, tipos_usados)
        if not escolha:
            continue
        resposta, pista = escolha
        entradas.append({
            "id": f.id, "resposta": resposta, "titulo": f.titulo, "artista": f.artista,
            "capa": f.capa, "genero": genero_traduzido(f.genero), "decada": f.decada,
            "pista": pista, "inicio": INICIO_EXCERTO_SEGUNDOS,
        })

    grelha = gerar_grelha(entradas)
    if grelha.get("erro") or len(grelha.get("colocadas", [])) < 5:
        raise RuntimeError(f"Não consegui montar puzzle de {data} com o catálogo atual.")

    ids_colocados = {c["entradaId"] for c in grelha["colocadas"]}
    entradas_finais = [e for e in entradas if e["id"] in ids_colocados]

    return {
        "id": data.isoformat(),
        "nome": f"Tugle de {data.strftime('%d/%m/%Y')}" + (f" — {nome_tema}" if nome_tema else ""),
        "data": data.isoformat(),
        "tema": nome_tema,
        "entradas": entradas_finais,
        "grelha": {
            "linhas": grelha["linhas"], "colunas": grelha["colunas"],
            "colocadas": grelha["colocadas"],
        },
    }


def id_puzzle_modo(data: dt.date, origem: str, decada: int | None) -> str:
    sufixo_origem = origem if origem in ("nacional", "internacional") else "todos"
    sufixo_decada = str(decada) if decada else "todas"
    return f"{data.isoformat()}--{sufixo_origem}--{sufixo_decada}"


async def montar_lista_stream(origem: str, decada: int | None, quantidade: int) -> list[dict]:
    """Para a página de stream — ao contrário do puzzle normal, é gerado
    na hora, sempre diferente, sem grelha (não faz falta, o stream mostra
    uma música de cada vez) e sem ficar gravado. É assim de propósito:
    o streamer quer poder jogar várias rondas diferentes ao longo do dia,
    não o mesmo puzzle fixo."""
    async with Sessao() as sessao:
        candidatas = list((await sessao.execute(select(Faixa))).scalars().all())

    candidatas = [f for f in candidatas if candidatos_resposta(f)]
    if origem == "nacional":
        candidatas = [f for f in candidatas if not eh_internacional(f.artista)]
    elif origem == "internacional":
        candidatas = [f for f in candidatas if eh_internacional(f.artista)]
    if decada:
        candidatas = [f for f in candidatas if f.decada == decada]

    if len(candidatas) < min(quantidade, 6):
        raise RuntimeError(
            f"Só há {len(candidatas)} faixas com este filtro — tenta pedir menos músicas, "
            "ou muda a origem/década."
        )

    semente = f"stream-{uuid4()}"
    aleatorio = random.Random(semente)
    aleatorio.shuffle(candidatas)
    candidatas = candidatas[:quantidade]

    entradas = []
    respostas_usadas: set[str] = set()
    tipos_usados: dict[str, int] = {}
    for f in candidatas:
        escolha = escolher_entrada(f, semente, respostas_usadas, tipos_usados)
        if not escolha:
            continue
        resposta, pista = escolha
        entradas.append({
            "id": f.id, "resposta": resposta, "titulo": f.titulo, "artista": f.artista,
            "capa": f.capa, "genero": genero_traduzido(f.genero), "decada": f.decada,
            "pista": pista, "inicio": INICIO_EXCERTO_SEGUNDOS,
        })
    return entradas


async def montar_puzzle_modo(data: dt.date, origem: str, decada: int | None) -> dict:
    """Puzzle diário de um modo (origem e/ou década) — tal como o puzzle
    de hoje normal, é gravado e partilhado: todos os que escolherem a
    mesma combinação no mesmo dia veem exatamente o mesmo puzzle. Nunca
    gerado na hora."""
    async with Sessao() as sessao:
        candidatas = list((await sessao.execute(select(Faixa))).scalars().all())

    candidatas = [f for f in candidatas if candidatos_resposta(f)]
    if origem == "nacional":
        candidatas = [f for f in candidatas if not eh_internacional(f.artista)]
    elif origem == "internacional":
        candidatas = [f for f in candidatas if eh_internacional(f.artista)]
    if decada:
        candidatas = [f for f in candidatas if f.decada == decada]

    if len(candidatas) < 6:
        descricao = (f"dos anos {decada}" if decada else "") + (f" ({origem})" if origem != "todos" else "")
        raise RuntimeError(
            f"Só há {len(candidatas)} faixas {descricao or 'com este filtro'} — precisa de pelo menos 6. "
            "O catálogo ainda está a crescer nessa zona."
        )

    semente = id_puzzle_modo(data, origem, decada)
    aleatorio = random.Random(semente)
    candidatas = baralhar_por_popularidade(candidatas, aleatorio)[:ENTRADAS_POR_PUZZLE]

    entradas = []
    respostas_usadas: set[str] = set()
    tipos_usados: dict[str, int] = {}
    for f in candidatas:
        escolha = escolher_entrada(f, semente, respostas_usadas, tipos_usados)
        if not escolha:
            continue
        resposta, pista = escolha
        entradas.append({
            "id": f.id, "resposta": resposta, "titulo": f.titulo, "artista": f.artista,
            "capa": f.capa, "genero": genero_traduzido(f.genero), "decada": f.decada,
            "pista": pista, "inicio": INICIO_EXCERTO_SEGUNDOS,
        })

    grelha = gerar_grelha(entradas)
    if grelha.get("erro") or len(grelha.get("colocadas", [])) < 5:
        raise RuntimeError(f"Não consegui montar este puzzle para {data}.")

    ids_colocados = {c["entradaId"] for c in grelha["colocadas"]}
    entradas_finais = [e for e in entradas if e["id"] in ids_colocados]

    nome_origem = {"nacional": "Nacional", "internacional": "Internacional"}.get(origem, "")
    partes_nome = [p for p in [nome_origem, f"anos {decada}" if decada else ""] if p]
    nome = f"Tugle de {data.strftime('%d/%m/%Y')}" + (" — " + ", ".join(partes_nome) if partes_nome else "")

    return {
        "id": id_puzzle_modo(data, origem, decada),
        "nome": nome,
        "data": data.isoformat(),
        "entradas": entradas_finais,
        "grelha": {
            "linhas": grelha["linhas"], "colunas": grelha["colunas"],
            "colocadas": grelha["colocadas"],
        },
    }


async def obter_ou_criar_modo(data: dt.date, origem: str, decada: int | None) -> dict:
    if origem == "todos" and not decada:
        return await obter_ou_criar(data)  # é literalmente o puzzle do dia normal
    pid = id_puzzle_modo(data, origem, decada)
    async with _trinco(pid):
        guardado = await puzzle_guardado(pid)
        if guardado and not puzzle_desatualizado(guardado):
            return guardado
        puzzle = await montar_puzzle_modo(data, origem, decada)
        await _guardar(pid, puzzle)
        return puzzle


_cache_puzzles: dict[str, dict] = {}
_trincos: dict[str, asyncio.Lock] = {}


def _trinco(pid: str) -> asyncio.Lock:
    """Um lock por puzzle: vários pedidos à meia-noite ou no arranque não
    montam o mesmo puzzle em paralelo."""
    return _trincos.setdefault(pid, asyncio.Lock())


async def puzzle_guardado(pid: str) -> dict | None:
    """O puzzle gravado (com respostas), para verificar palavras. Fica em
    memória: depois de gravado, um puzzle não muda."""
    if pid in _cache_puzzles:
        return _cache_puzzles[pid]
    async with Sessao() as sessao:
        guardado = await sessao.get(PuzzleGuardado, pid)
    if not guardado:
        return None
    if len(_cache_puzzles) > 200:
        _cache_puzzles.clear()
    _cache_puzzles[pid] = guardado.conteudo
    return guardado.conteudo


async def _guardar(pid: str, puzzle: dict) -> None:
    async with Sessao() as sessao:
        await sessao.merge(PuzzleGuardado(data=pid, conteudo=puzzle))
        await sessao.commit()
    _cache_puzzles[pid] = puzzle


async def gerar_e_guardar(data: dt.date) -> dict:
    puzzle = await montar_puzzle(data)
    async with Sessao() as sessao:
        await sessao.merge(PuzzleGuardado(data=data.isoformat(), conteudo=puzzle))
        for e in puzzle["entradas"]:
            faixa = await sessao.get(Faixa, e["id"])
            if faixa:
                faixa.ultima_utilizacao = data.isoformat()
        await sessao.commit()
    _cache_puzzles[data.isoformat()] = puzzle
    return puzzle


def baralhar_por_popularidade(faixas: list, aleatorio: random.Random) -> list:
    """Baralha dando mais hipóteses às faixas mais ouvidas (amostragem
    ponderada: chave = u^(1/peso)). O peso vai de 1 (a menos popular do
    lote) a 4 (a mais popular), pela posição no ranking — as menos
    conhecidas continuam a poder sair, só que mais raramente."""
    ordenadas = sorted(faixas, key=lambda f: f.popularidade or 0)
    n = max(1, len(ordenadas) - 1)
    peso = {id(f): 1 + 3 * i / n for i, f in enumerate(ordenadas)}
    return sorted(faixas, key=lambda f: aleatorio.random() ** (1 / peso[id(f)]), reverse=True)


def _id_publico(indice: int) -> str:
    return f"e{indice + 1}"


def para_cliente(puzzle: dict) -> dict:
    """O que o browser recebe: grelha, pistas e áudio, SEM as respostas.
    Os ids das entradas são opacos (e1, e2…) para não deixar chegar à
    faixa da Deezer, e o áudio passa pelo puzzle. O jogo confirma cada
    palavra em /puzzle/{id}/verificar."""
    pid = puzzle["id"]
    publicos = {e["id"]: _id_publico(i) for i, e in enumerate(puzzle["entradas"])}
    entradas = []
    for i, e in enumerate(puzzle["entradas"]):
        entradas.append({
            "id": publicos[e["id"]], "pista": e.get("pista"), "genero": e.get("genero"),
            "decada": e.get("decada"), "inicio": e.get("inicio"),
            "audio": f"/puzzle/{pid}/audio/{i + 1}",
        })
    grelha = puzzle.get("grelha", {})
    colocadas = [
        {"entradaId": publicos.get(c["entradaId"], ""), "len": len(c["palavra"]),
         "r": c["r"], "c": c["c"], "dir": c["dir"], "num": c.get("num")}
        for c in grelha.get("colocadas", [])
    ]
    return {
        "id": pid, "nome": puzzle.get("nome"), "data": puzzle.get("data"), "tema": puzzle.get("tema"),
        "verificacao": "servidor", "entradas": entradas,
        "grelha": {"linhas": grelha.get("linhas", 0), "colunas": grelha.get("colunas", 0), "colocadas": colocadas},
    }


def _entrada_e_palavra(puzzle: dict, id_publico: str) -> tuple[dict, str] | None:
    try:
        indice = int(str(id_publico).lstrip("e")) - 1
    except ValueError:
        return None
    entradas = puzzle.get("entradas", [])
    if not (0 <= indice < len(entradas)):
        return None
    entrada = entradas[indice]
    for c in puzzle.get("grelha", {}).get("colocadas", []):
        if c.get("entradaId") == entrada["id"]:
            return entrada, c["palavra"]
    return None


def _info(entrada: dict, palavra: str) -> dict:
    return {"palavra": palavra, "titulo": entrada.get("titulo"),
            "artista": entrada.get("artista"), "capa": entrada.get("capa")}


def verificar_palavras(puzzle: dict, pedidos: list[tuple[str, str]]) -> dict:
    """Para cada (id público, palavra escrita): se estiver certa devolve a
    resposta e a música; se não, só as posições erradas (o mesmo que o
    jogo já mostrava a vermelho)."""
    resultados = {}
    for id_publico, escrita in pedidos:
        achado = _entrada_e_palavra(puzzle, id_publico)
        if not achado:
            continue
        entrada, palavra = achado
        escrita = normalizar(escrita or "")
        if escrita == palavra:
            resultados[id_publico] = {"certa": True, **_info(entrada, palavra)}
        else:
            erradas = [i for i in range(len(palavra)) if i >= len(escrita) or escrita[i] != palavra[i]]
            resultados[id_publico] = {"certa": False, "erradas": erradas}
    return resultados


def revelar_entrada(puzzle: dict, id_publico: str, tipo: str, letras: list[str] | None = None) -> dict | None:
    """Ajudas do Check. 'letra': uma letra ainda errada ou vazia, ao acaso;
    'palavra': a palavra inteira com a música."""
    achado = _entrada_e_palavra(puzzle, id_publico)
    if not achado:
        return None
    entrada, palavra = achado
    if tipo == "palavra":
        return {"certa": True, **_info(entrada, palavra)}
    letras = [normalizar(x or "")[:1] for x in (letras or [])]
    faltam = [i for i in range(len(palavra)) if i >= len(letras) or letras[i] != palavra[i]]
    if not faltam:
        return {"completa": True}
    i = random.choice(faltam)
    return {"indice": i, "letra": palavra[i]}


def puzzle_desatualizado(puzzle: dict) -> bool:
    """Deteta puzzles gravados por uma versão antiga do gerador (sem pista,
    com respostas fora dos limites actuais, ou com a grelha a usar a chave
    antiga 'entrada_id' em vez de 'entradaId')."""
    ids_validos = {e.get("id") for e in puzzle.get("entradas", [])}
    grelha = puzzle.get("grelha", {})
    linhas, colunas = grelha.get("linhas", 0), grelha.get("colunas", 0)
    posicoes_vistas = set()
    for c in grelha.get("colocadas", []):
        if c.get("entradaId") not in ids_validos:
            return True
        comprimento = len(c.get("palavra", ""))
        if c.get("dir") == "down" and c.get("r", 0) + comprimento > linhas:
            return True
        if c.get("dir") == "across" and c.get("c", 0) + comprimento > colunas:
            return True
        chave_posicao = (c.get("r"), c.get("c"), c.get("dir"))
        if chave_posicao in posicoes_vistas:
            return True  # duas palavras diferentes a começar na mesma casa e direção
        posicoes_vistas.add(chave_posicao)
    # Só falhas de estrutura: mudar a lista de artistas ou as traduções de
    # género não pode fazer o puzzle do dia mudar a meio do dia.
    for e in puzzle.get("entradas", []):
        if not e.get("pista"):
            return True
        if not e.get("inicio"):
            return True
        if not (3 <= len(normalizar(e.get("resposta", ""))) <= 14):
            return True
    return False


async def obter_ou_criar(data: dt.date) -> dict:
    async with _trinco(data.isoformat()):
        guardado = await puzzle_guardado(data.isoformat())
        if guardado and not puzzle_desatualizado(guardado):
            return guardado
        return await gerar_e_guardar(data)
