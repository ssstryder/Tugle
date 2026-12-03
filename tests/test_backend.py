"""Testes das funções puras do backend (pacote tugle): não precisam de rede nem de base de dados."""

import datetime as dt

import pytest

from tugle import artistas, calendario, limites, texto
from tugle.grelha import gerar_grelha


@pytest.mark.parametrize("ano, esperado", [
    (2024, dt.date(2024, 3, 31)),
    (2025, dt.date(2025, 4, 20)),
    (2026, dt.date(2026, 4, 5)),
    (2027, dt.date(2027, 3, 28)),
])
def test_calcular_pascoa(ano, esperado):
    assert calendario.calcular_pascoa(ano) == esperado


def test_tema_do_dia():
    assert calendario.tema_do_dia(dt.date(2026, 12, 25))[0] == "Natal"
    assert calendario.tema_do_dia(dt.date(2026, 4, 5))[0] == "Páscoa"
    assert calendario.tema_do_dia(dt.date(2026, 2, 17))[0] == "Carnaval"  # Páscoa - 47 dias
    assert calendario.tema_do_dia(dt.date(2026, 6, 3)) is None


@pytest.mark.parametrize("entrada, esperado", [
    ("Canção do Mar", "CANCAODOMAR"),
    ("Ó Gente da Minha Terra!", "OGENTEDAMINHATERRA"),
    ("", ""),
    (None, ""),
])
def test_normalizar(entrada, esperado):
    assert texto.normalizar(entrada) == esperado


@pytest.mark.parametrize("entrada, esperado", [
    ("Amar Pelos Dois (Ao Vivo)", "Amar Pelos Dois"),
    ("Chuva [Remastered 2005]", "Chuva"),
    ("Grândola (feat. Alguém)", "Grândola"),
    ("Sem Nada (Parte 1)", "Sem Nada (Parte 1)"),
])
def test_limpar_titulo(entrada, esperado):
    assert texto.limpar_titulo(entrada) == esperado


def test_artistas_do_dia_e_deterministico():
    dia = dt.date(2026, 5, 1)
    assert artistas.artistas_do_dia(dia, 5) == artistas.artistas_do_dia(dia, 5)
    assert len(set(artistas.artistas_do_dia(dia, 5))) == 5


def _celulas(grelha):
    """Letra de cada célula, falhando se duas palavras discordarem numa célula."""
    mapa = {}
    for p in grelha["colocadas"]:
        dr, dc = (1, 0) if p["dir"] == "down" else (0, 1)
        for i, letra in enumerate(p["palavra"]):
            pos = (p["r"] + dr * i, p["c"] + dc * i)
            assert mapa.setdefault(pos, letra) == letra, f"conflito em {pos}"
    return mapa


def test_gerar_grelha_coerente():
    respostas = ["AMALIA", "MARIZA", "FADO", "LISBOA", "GUITARRA", "SAUDADE", "TEJO", "ALFAMA"]
    grelha = gerar_grelha([{"id": i, "resposta": r} for i, r in enumerate(respostas)])

    mapa = _celulas(grelha)
    assert all(0 <= r < grelha["linhas"] and 0 <= c < grelha["colunas"] for r, c in mapa)
    colocadas = {p["palavra"] for p in grelha["colocadas"]}
    assert colocadas | set(grelha["falhadas"]) == set(respostas)
    assert len(colocadas) >= 2
    # cada palavra (além da primeira) cruza outra
    assert len(mapa) < sum(len(p) for p in colocadas)


def test_gerar_grelha_numeracao_partilhada():
    grelha = gerar_grelha([{"id": 1, "resposta": "FADO"}, {"id": 2, "resposta": "FAMA"}])
    if len(grelha["colocadas"]) == 2:
        a, d = grelha["colocadas"]
        if (a["r"], a["c"]) == (d["r"], d["c"]):
            assert a["num"] == d["num"]


def test_gerar_grelha_sem_respostas_validas():
    assert "erro" in gerar_grelha([{"id": 1, "resposta": "A"}])
    assert "erro" in gerar_grelha([])


def test_limite_excedido(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(limites.time, "time", lambda: agora[0])
    limites._PEDIDOS_POR_CHAVE.clear()
    for _ in range(3):
        assert not limites.limite_excedido("t:1", maximo=3, janela_segundos=60)
    assert limites.limite_excedido("t:1", maximo=3, janela_segundos=60)
    assert not limites.limite_excedido("t:2", maximo=3, janela_segundos=60)  # outra chave
    agora[0] += 61
    assert not limites.limite_excedido("t:1", maximo=3, janela_segundos=60)


def test_limitador_apaga_chaves_antigas(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(limites.time, "time", lambda: agora[0])
    limites._PEDIDOS_POR_CHAVE.clear()
    monkeypatch.setattr(limites, "_ULTIMA_LIMPEZA", 0.0)
    limites.limite_excedido("velho", maximo=5, janela_segundos=60)
    agora[0] += limites._JANELA_MAXIMA + limites._INTERVALO_LIMPEZA + 1
    limites.limite_excedido("novo", maximo=5, janela_segundos=60)
    assert "velho" not in limites._PEDIDOS_POR_CHAVE
    assert "novo" in limites._PEDIDOS_POR_CHAVE


class _Pedido:
    def __init__(self, headers, host="10.0.0.1"):
        self.headers = headers
        self.client = type("C", (), {"host": host})()


def test_ip_do_cliente():
    assert limites.ip_do_cliente(_Pedido({})) == "10.0.0.1"
    assert limites.ip_do_cliente(_Pedido({"x-forwarded-for": "1.2.3.4"})) == "1.2.3.4"
    # entradas à esquerda podem ser inventadas pelo cliente: conta a última
    assert limites.ip_do_cliente(_Pedido({"x-forwarded-for": "9.9.9.9, 1.2.3.4"})) == "1.2.3.4"


def test_paginas_levam_versao_nos_estaticos():
    from tugle.rotas import paginas

    for ficheiro in [paginas.FICHEIRO_INICIO, paginas.FICHEIRO_FRONTEND, paginas.FICHEIRO_GUESSER, paginas.FICHEIRO_STREAM]:
        html = paginas.html_com_versoes(ficheiro)
        refs = paginas._REF_ESTATICO.findall(ficheiro.read_text(encoding="utf-8"))
        assert refs, ficheiro.name
        for _, caminho, _ in refs:
            assert f'{caminho}?v=' in html, (ficheiro.name, caminho)


# --- Respostas só no servidor -----------------------------------------------
import json as _json

from tugle import puzzle as _puzzle

_PUZZLE_TESTE = {
    "id": "2026-12-03", "nome": "Tugle de teste", "data": "2026-12-03", "tema": None,
    "entradas": [
        {"id": "3711923792", "resposta": "Sabes lá", "titulo": "Sabes lá", "artista": "Bispo",
         "capa": "https://x/capa.jpg", "genero": "Rap", "decada": 2010, "pista": "Uma música de Bispo.", "inicio": 10},
        {"id": "999", "resposta": "Ana Moura", "titulo": "Desfado", "artista": "Ana Moura",
         "capa": "", "genero": "Fado", "decada": 2010, "pista": "Quem canta “Desfado”?", "inicio": 10},
    ],
    "grelha": {"linhas": 9, "colunas": 8, "falhadas": ["SEGREDO"], "colocadas": [
        {"entradaId": "3711923792", "palavra": "SABESLA", "r": 0, "c": 0, "dir": "across", "num": 1},
        {"entradaId": "999", "palavra": "ANAMOURA", "r": 0, "c": 1, "dir": "down", "num": 2},
    ]},
}


def test_para_cliente_nao_revela_respostas_nem_faixas():
    texto_cliente = _json.dumps(_puzzle.para_cliente(_PUZZLE_TESTE), ensure_ascii=False)
    # (as pistas mencionam o artista ou o título de propósito; o resto não pode aparecer)
    for segredo in ("SABESLA", "Sabes lá", "ANAMOURA", "Ana Moura", "3711923792", "capa.jpg", "SEGREDO"):
        assert segredo not in texto_cliente
    cliente = _puzzle.para_cliente(_PUZZLE_TESTE)
    assert cliente["verificacao"] == "servidor"
    assert cliente["grelha"]["colocadas"][0]["len"] == 7
    assert cliente["entradas"][0]["audio"] == "/puzzle/2026-12-03/audio/1"


def test_verificar_palavras_certa_e_errada():
    r = _puzzle.verificar_palavras(_PUZZLE_TESTE, [("e1", "sabesla"), ("e2", "ANAMOUXX"), ("e9", "X")])
    assert r["e1"]["certa"] and r["e1"]["titulo"] == "Sabes lá"
    assert r["e2"] == {"certa": False, "erradas": [6, 7]}
    assert "e9" not in r


def test_revelar_letra_so_onde_falta():
    r = _puzzle.revelar_entrada(_PUZZLE_TESTE, "e1", "letra", list("SABESL") + [""])
    assert r == {"indice": 6, "letra": "A"}
    assert _puzzle.revelar_entrada(_PUZZLE_TESTE, "e1", "letra", list("SABESLA")) == {"completa": True}
    assert _puzzle.revelar_entrada(_PUZZLE_TESTE, "e2", "palavra")["palavra"] == "ANAMOURA"


def test_rota_verificar_usa_o_puzzle_gravado(monkeypatch):
    from fastapi.testclient import TestClient
    from tugle.app import app
    monkeypatch.setitem(_puzzle._cache_puzzles, "2026-12-03", _PUZZLE_TESTE)
    cliente = TestClient(app)  # sem "with": não corre o arranque (catálogo, rede)
    r = cliente.post("/puzzle/2026-12-03/verificar", json={"pedidos": [{"entrada": "e1", "palavra": "SABESLA"}]})
    assert r.status_code == 200 and r.json()["resultados"]["e1"]["certa"]
    assert cliente.post("/puzzle/x'--/verificar", json={"pedidos": []}).status_code == 400


def test_estrutura_valida_nao_depende_da_lista_de_artistas():
    p = _json.loads(_json.dumps(_PUZZLE_TESTE))
    p["entradas"][0]["artista"] = "Artista que saiu da lista"
    assert not _puzzle.puzzle_desatualizado(p)
