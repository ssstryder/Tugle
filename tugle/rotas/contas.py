"""Contas (email + password), sessoes e progresso guardado por conta."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import random
import re
import secrets

import bcrypt
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import select

from tugle.db import Conta, Jogador, ProgressoConta, Sessao, SessaoConta
from tugle.limites import limitar_conta, limitar_progresso
from tugle.nomes import limpar_nome

router = APIRouter()


EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DadosRegisto(BaseModel):
    email: str
    password: str
    nome: str = "Jogador"


class DadosLogin(BaseModel):
    email: str
    password: str


def gerar_codigo() -> str:
    letras = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem 0/O/1/I, para não confundir
    return "".join(random.choice(letras) for _ in range(6))


DURACAO_SESSAO = dt.timedelta(days=90)
MAX_BYTES_PASSWORD = 72  # o bcrypt não aceita mais do que isto
# hash a comparar quando a conta não existe, para o login demorar o mesmo
# (senão o tempo de resposta dizia que emails têm conta)
_HASH_FALSO = bcrypt.hashpw(b"tugle-sem-conta", bcrypt.gensalt()).decode()


def _hash_token(token: str) -> str:
    """Na base de dados fica só o sha256 do token: quem a ler não consegue
    entrar nas contas."""
    return hashlib.sha256(token.encode()).hexdigest()


def _expirada(s: SessaoConta) -> bool:
    try:
        criada = dt.datetime.fromisoformat(s.criada_em)
    except (TypeError, ValueError):
        return True
    return dt.datetime.now(dt.timezone.utc) - criada > DURACAO_SESSAO


def _validar_password(password: str) -> bytes:
    dados = password.encode()
    if len(dados) > MAX_BYTES_PASSWORD:
        raise HTTPException(400, "A password é demasiado longa (máximo 72 caracteres).")
    return dados


async def criar_sessao_conta(email: str) -> str:
    token = secrets.token_urlsafe(32)
    async with Sessao() as sessao:
        sessao.add(SessaoConta(token=_hash_token(token), email=email,
                               criada_em=dt.datetime.now(dt.timezone.utc).isoformat()))
        await sessao.commit()
    return token


async def resolver_conta(authorization: str | None = Header(None)) -> Conta | None:
    """Devolve a conta associada ao token, ou None sem levantar erro —
    para endpoints onde estar autenticado é opcional."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        return None
    async with Sessao() as sessao:
        sessao_conta = await sessao.get(SessaoConta, _hash_token(token))
        if not sessao_conta:
            # sessão de antes de os tokens serem guardados com hash: passa a hash
            antiga = await sessao.get(SessaoConta, token)
            if not antiga:
                return None
            sessao_conta = SessaoConta(token=_hash_token(token), email=antiga.email, criada_em=antiga.criada_em)
            await sessao.delete(antiga)
            sessao.add(sessao_conta)
            await sessao.commit()
        if _expirada(sessao_conta):
            await sessao.delete(sessao_conta)
            await sessao.commit()
            return None
        return await sessao.get(Conta, sessao_conta.email)


async def exigir_conta(authorization: str | None = Header(None)) -> Conta:
    conta = await resolver_conta(authorization)
    if not conta:
        raise HTTPException(401, "Sessão inválida ou expirada. Inicia sessão outra vez.")
    return conta


@router.post("/conta/registar")
async def registar_conta(dados: DadosRegisto, _: None = Depends(limitar_conta)) -> dict:
    email = dados.email.strip().lower()
    if not EMAIL_REGEX.match(email):
        raise HTTPException(400, "Email inválido.")
    if len(dados.password) < 6:
        raise HTTPException(400, "A password tem de ter pelo menos 6 caracteres.")
    password = _validar_password(dados.password)
    nome = limpar_nome(dados.nome)
    agora = dt.datetime.now(dt.timezone.utc).isoformat()
    async with Sessao() as sessao:
        if await sessao.get(Conta, email):
            raise HTTPException(409, "Já existe uma conta com este email.")
        codigo = gerar_codigo()
        while await sessao.get(Jogador, codigo):  # (praticamente nunca colide, mas por garantia)
            codigo = gerar_codigo()
        senha_hash = (await run_in_threadpool(bcrypt.hashpw, password, bcrypt.gensalt())).decode()
        sessao.add(Conta(email=email, senha_hash=senha_hash, nome=nome, codigo=codigo, criada_em=agora))
        sessao.add(Jogador(codigo=codigo, nome=nome, atualizado_em=agora))
        await sessao.commit()
    token = await criar_sessao_conta(email)
    return {"token": token, "codigo": codigo, "nome": nome, "email": email}


@router.post("/conta/entrar")
async def entrar_conta(dados: DadosLogin, _: None = Depends(limitar_conta)) -> dict:
    email = dados.email.strip().lower()
    password = dados.password.encode()
    async with Sessao() as sessao:
        conta = await sessao.get(Conta, email)
    alvo = conta.senha_hash if conta else _HASH_FALSO
    certa = len(password) <= MAX_BYTES_PASSWORD and await run_in_threadpool(bcrypt.checkpw, password, alvo.encode())
    if not conta or not certa:
        raise HTTPException(401, "Email ou password incorretos.")
    token = await criar_sessao_conta(email)
    return {"token": token, "codigo": conta.codigo, "nome": conta.nome, "email": conta.email}


@router.post("/conta/sair")
async def sair_conta(authorization: str | None = Header(None)) -> dict:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        async with Sessao() as sessao:
            for chave in (_hash_token(token), token):
                s = await sessao.get(SessaoConta, chave)
                if s:
                    await sessao.delete(s)
            await sessao.commit()
    return {"ok": True}


@router.get("/conta/eu")
async def conta_atual(conta: Conta = Depends(exigir_conta)) -> dict:
    return {"email": conta.email, "codigo": conta.codigo, "nome": conta.nome}


class DadosProgresso(BaseModel):
    conteudo: dict
    concluido: bool = False
    sem_ajuda: bool | None = None


@router.put("/conta/progresso/{puzzle_id}")
async def guardar_progresso_conta(
    puzzle_id: str,
    dados: DadosProgresso,
    conta: Conta = Depends(exigir_conta),
    _: None = Depends(limitar_progresso),
) -> dict:
    if len(puzzle_id) > 64:
        raise HTTPException(400, "Puzzle inválido.")
    if len(json.dumps(dados.conteudo)) > 50_000:
        raise HTTPException(413, "Progresso demasiado grande.")
    agora = dt.datetime.now(dt.timezone.utc).isoformat()
    async with Sessao() as sessao:
        registo = await sessao.get(ProgressoConta, (conta.email, puzzle_id))
        if not registo:
            registo = ProgressoConta(email=conta.email, puzzle_id=puzzle_id)
            sessao.add(registo)
        registo.conteudo = dados.conteudo
        registo.concluido = dados.concluido
        registo.sem_ajuda = dados.sem_ajuda
        registo.atualizado_em = agora
        await sessao.commit()
    return {"ok": True}


@router.get("/conta/progresso")
async def listar_progresso_conta(conta: Conta = Depends(exigir_conta)) -> list[dict]:
    """Tudo o progresso guardado nesta conta — usado para preencher um
    dispositivo novo (ou o localStorage depois de o limpares) assim que
    inicias sessão."""
    async with Sessao() as sessao:
        resultado = await sessao.execute(
            select(ProgressoConta).where(ProgressoConta.email == conta.email)
        )
        registos = resultado.scalars().all()
    return [
        {
            "puzzle_id": r.puzzle_id,
            "conteudo": r.conteudo,
            "concluido": r.concluido,
            "sem_ajuda": r.sem_ajuda,
            "atualizado_em": r.atualizado_em,
        }
        for r in registos
    ]
