"""Autorizacao das escritas por codigo de jogador (segredo por dispositivo
ou sessao da conta) e limpeza de nomes. Corre contra um SQLite temporario,
sem rede e sem tocar no tugle.db do repositorio."""

import asyncio
from collections import defaultdict, deque

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from tugle import limites
from tugle.db import Jogador
from tugle.migracoes import aplicar_migracoes
from tugle.nomes import limpar_nome
from tugle.rotas import contas, jogadores


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    # NullPool: o TestClient corre noutro ciclo de eventos, nao se reaproveitam ligacoes
    motor = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'teste.db'}", poolclass=NullPool)
    asyncio.run(aplicar_migracoes(motor))
    sessao = async_sessionmaker(motor, expire_on_commit=False)
    monkeypatch.setattr(jogadores, "Sessao", sessao)
    monkeypatch.setattr(contas, "Sessao", sessao)
    # os limitadores sao em memoria e partilhados entre testes
    monkeypatch.setattr(limites, "_PEDIDOS_POR_CHAVE", defaultdict(deque))

    app = FastAPI()
    app.include_router(jogadores.router)
    app.include_router(contas.router)
    with TestClient(app) as c:
        c.sessao = sessao
        yield c


def _stats(nome="Ana", total=3):
    return {"nome": nome, "total": total, "sem_ajuda": 1, "streak": 2}


def _registar(cliente, email="ana@exemplo.pt", nome="Ana"):
    r = cliente.post("/conta/registar", json={"email": email, "password": "segredo123", "nome": nome})
    assert r.status_code == 200, r.text
    return r.json()


def test_primeira_escrita_recebe_segredo(cliente):
    r = cliente.post("/jogador/ABCD12", json=_stats())
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["ok"] is True
    assert isinstance(corpo["segredo"], str) and len(corpo["segredo"]) >= 24

    async def ler():
        async with cliente.sessao() as s:
            return await s.get(Jogador, "ABCD12")
    jogador = asyncio.run(ler())
    # guarda so o hash, nunca o segredo
    assert jogador.segredo_hash and jogador.segredo_hash != corpo["segredo"]
    assert len(jogador.segredo_hash) == 64


def test_segunda_escrita_sem_segredo_ou_errado_e_recusada(cliente):
    segredo = cliente.post("/jogador/ABCD12", json=_stats()).json()["segredo"]

    r = cliente.post("/jogador/ABCD12", json=_stats(nome="Intruso", total=999))
    assert r.status_code == 403
    r = cliente.post("/jogador/ABCD12", json=_stats(nome="Intruso", total=999),
                     headers={"X-Jogador-Segredo": "errado"})
    assert r.status_code == 403
    r = cliente.post("/jogador/ABCD12", json=_stats(nome="Intruso", total=999),
                     headers={"X-Jogador-Segredo": segredo + "x"})
    assert r.status_code == 403

    publico = cliente.get("/jogador/ABCD12").json()
    assert publico["nome"] == "Ana" and publico["total"] == 3
    assert "segredo" not in publico and "segredo_hash" not in publico


def test_escrita_com_segredo_certo_e_aceite(cliente):
    segredo = cliente.post("/jogador/ABCD12", json=_stats()).json()["segredo"]
    r = cliente.post("/jogador/abcd12", json=_stats(nome="Ana B", total=7),
                     headers={"X-Jogador-Segredo": segredo})
    assert r.status_code == 200
    assert r.json() == {"ok": True}  # nao gera outro segredo
    assert cliente.get("/jogador/ABCD12").json()["total"] == 7


def test_jogador_antigo_sem_segredo_fica_de_quem_escreve_primeiro(cliente):
    async def criar_antigo():
        async with cliente.sessao() as s:
            s.add(Jogador(codigo="VELHO1", nome="Velho", atualizado_em=""))
            await s.commit()
    asyncio.run(criar_antigo())

    r = cliente.post("/jogador/VELHO1", json=_stats(nome="Velho"))
    assert r.status_code == 200 and r.json()["segredo"]
    assert cliente.post("/jogador/VELHO1", json=_stats(nome="Outro")).status_code == 403


def test_conta_autoriza_o_proprio_codigo(cliente):
    conta = _registar(cliente)
    cabecalho = {"Authorization": "Bearer " + conta["token"]}

    # sem sessao: o codigo esta ligado a uma conta, nao ha confianca no primeiro uso
    assert cliente.post("/jogador/" + conta["codigo"], json=_stats()).status_code == 403

    r = cliente.post("/jogador/" + conta["codigo"], json=_stats(total=5), headers=cabecalho)
    assert r.status_code == 200
    assert r.json() == {"ok": True}
    assert cliente.get("/jogador/" + conta["codigo"]).json()["total"] == 5

    # a sessao de uma conta nao autoriza o codigo de outra pessoa
    segredo = cliente.post("/jogador/OUTRO1", json=_stats()).json()["segredo"]
    assert segredo
    assert cliente.post("/jogador/OUTRO1", json=_stats(), headers=cabecalho).status_code == 403
    # nem um token inventado
    assert cliente.post("/jogador/" + conta["codigo"], json=_stats(),
                        headers={"Authorization": "Bearer inventado"}).status_code == 403


def test_amizade_exige_autorizacao_para_o_codigo(cliente):
    segredo_ana = cliente.post("/jogador/ANA111", json=_stats("Ana")).json()["segredo"]
    cliente.post("/jogador/BRUNO1", json=_stats("Bruno"))

    # sem segredo nao se cria amizade em nome da Ana
    r = cliente.post("/amizade", json={"codigo": "ANA111", "amigo": "BRUNO1"})
    assert r.status_code == 403
    assert cliente.get("/amizade/ANA111").json() == []

    r = cliente.post("/amizade", json={"codigo": "ANA111", "amigo": "BRUNO1"},
                     headers={"X-Jogador-Segredo": segredo_ana})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert [a["codigo"] for a in cliente.get("/amizade/BRUNO1").json()] == ["ANA111"]

    # sem segredo nao se apaga a amizade em nome da Ana
    r = cliente.request("DELETE", "/amizade", json={"codigo": "ANA111", "amigo": "BRUNO1"})
    assert r.status_code == 403
    r = cliente.request("DELETE", "/amizade", json={"codigo": "ANA111", "amigo": "BRUNO1"},
                        headers={"X-Jogador-Segredo": "errado"})
    assert r.status_code == 403
    assert len(cliente.get("/amizade/ANA111").json()) == 1

    r = cliente.request("DELETE", "/amizade", json={"codigo": "ANA111", "amigo": "BRUNO1"},
                        headers={"X-Jogador-Segredo": segredo_ana})
    assert r.status_code == 200
    assert cliente.get("/amizade/ANA111").json() == []
    assert cliente.get("/amizade/BRUNO1").json() == []


def test_amizade_de_codigo_novo_cria_jogador_e_devolve_segredo(cliente):
    cliente.post("/jogador/BRUNO1", json=_stats("Bruno"))
    r = cliente.post("/amizade", json={"codigo": "NOVO12", "amigo": "BRUNO1"})
    assert r.status_code == 200 and r.json()["segredo"]
    # o codigo novo ficou reservado
    assert cliente.post("/jogador/NOVO12", json=_stats()).status_code == 403


def test_amizade_com_sessao_da_conta(cliente):
    conta = _registar(cliente)
    cabecalho = {"Authorization": "Bearer " + conta["token"]}
    cliente.post("/jogador/BRUNO1", json=_stats("Bruno"))

    corpo = {"codigo": conta["codigo"], "amigo": "BRUNO1"}
    assert cliente.post("/amizade", json=corpo).status_code == 403
    assert cliente.post("/amizade", json=corpo, headers=cabecalho).status_code == 200
    assert cliente.request("DELETE", "/amizade", json=corpo).status_code == 403
    assert cliente.request("DELETE", "/amizade", json=corpo, headers=cabecalho).status_code == 200
    assert cliente.get("/amizade/" + conta["codigo"]).json() == []


@pytest.mark.parametrize("entrada, esperado", [
    ("  Ana  ", "Ana"),
    ("<script>alert(1)</script>", "scriptalert(1)/script"),
    ('Zé "o" & \'Rui\'', "Zé o  Rui"),
    ("a\x00b\x1fc\x7fd\ne", "abcde"),
    ("x" * 40, "x" * 24),
    ("", "Jogador"),
    ("   ", "Jogador"),
    ("<>&\"'", "Jogador"),
    (None, "Jogador"),
    ("João Ção 🎵", "João Ção 🎵"),
])
def test_limpar_nome(entrada, esperado):
    assert limpar_nome(entrada) == esperado


def test_nome_e_limpo_no_jogador_e_na_conta(cliente):
    r = cliente.post("/jogador/ABCD12", json=_stats(nome='<img src=x onerror="alert(1)">'))
    assert r.status_code == 200
    assert cliente.get("/jogador/ABCD12").json()["nome"] == "img src=x onerror=alert("

    conta = _registar(cliente, nome="<b>Rui</b>")
    assert conta["nome"] == "bRui/b"
    assert cliente.get("/jogador/" + conta["codigo"]).json()["nome"] == "bRui/b"


# --- contas: passwords longas, tokens com hash, expiração ---------------------
import datetime as _dt

from tugle.db import SessaoConta


def test_password_demasiado_longa_da_400_e_nao_500(cliente):
    r = cliente.post("/conta/registar", json={"email": "x@exemplo.pt", "password": "á" * 40, "nome": "X"})
    assert r.status_code == 400
    r = cliente.post("/conta/entrar", json={"email": "x@exemplo.pt", "password": "a" * 200})
    assert r.status_code == 401


def test_token_guardado_com_hash_e_sessao_expira(cliente):
    token = _registar(cliente)["token"]

    async def sessoes():
        async with cliente.sessao() as s:
            return list((await s.execute(__import__("sqlalchemy").select(SessaoConta))).scalars())
    guardadas = asyncio.run(sessoes())
    assert guardadas and all(g.token != token for g in guardadas)
    assert cliente.get("/conta/eu", headers={"Authorization": f"Bearer {token}"}).status_code == 200

    async def envelhecer():
        async with cliente.sessao() as s:
            for g in (await s.execute(__import__("sqlalchemy").select(SessaoConta))).scalars():
                g.criada_em = (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=91)).isoformat()
            await s.commit()
    asyncio.run(envelhecer())
    assert cliente.get("/conta/eu", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_sessao_antiga_sem_hash_continua_a_funcionar(cliente):
    _registar(cliente, email="b@exemplo.pt")

    async def criar_antiga():
        async with cliente.sessao() as s:
            s.add(SessaoConta(token="token-antigo-em-claro", email="b@exemplo.pt",
                              criada_em=_dt.datetime.now(_dt.timezone.utc).isoformat()))
            await s.commit()
    asyncio.run(criar_antiga())
    h = {"Authorization": "Bearer token-antigo-em-claro"}
    assert cliente.get("/conta/eu", headers=h).status_code == 200
    assert cliente.get("/conta/eu", headers=h).status_code == 200  # já convertida para hash
