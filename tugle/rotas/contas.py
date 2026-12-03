"""Contas (email + password), sessoes e progresso guardado por conta."""

from __future__ import annotations

import datetime as dt
import random
import re
import secrets

import bcrypt
from fastapi import APIRouter, Depends, Header, HTTPException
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


async def criar_sessao_conta(email: str) -> str:
    token = secrets.token_urlsafe(32)
    async with Sessao() as sessao:
        sessao.add(SessaoConta(token=token, email=email, criada_em=dt.datetime.now(dt.timezone.utc).isoformat()))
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
        sessao_conta = await sessao.get(SessaoConta, token)
        if not sessao_conta:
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
    nome = limpar_nome(dados.nome)
    agora = dt.datetime.now(dt.timezone.utc).isoformat()
    async with Sessao() as sessao:
        if await sessao.get(Conta, email):
            raise HTTPException(409, "Já existe uma conta com este email.")
        codigo = gerar_codigo()
        while await sessao.get(Jogador, codigo):  # (praticamente nunca colide, mas por garantia)
            codigo = gerar_codigo()
        senha_hash = bcrypt.hashpw(dados.password.encode(), bcrypt.gensalt()).decode()
        sessao.add(Conta(email=email, senha_hash=senha_hash, nome=nome, codigo=codigo, criada_em=agora))
        sessao.add(Jogador(codigo=codigo, nome=nome, atualizado_em=agora))
        await sessao.commit()
    token = await criar_sessao_conta(email)
    return {"token": token, "codigo": codigo, "nome": nome, "email": email}


@router.post("/conta/entrar")
async def entrar_conta(dados: DadosLogin, _: None = Depends(limitar_conta)) -> dict:
    email = dados.email.strip().lower()
    async with Sessao() as sessao:
        conta = await sessao.get(Conta, email)
    if not conta or not bcrypt.checkpw(dados.password.encode(), conta.senha_hash.encode()):
        raise HTTPException(401, "Email ou password incorretos.")
    token = await criar_sessao_conta(email)
    return {"token": token, "codigo": conta.codigo, "nome": conta.nome, "email": conta.email}


@router.post("/conta/sair")
async def sair_conta(authorization: str | None = Header(None)) -> dict:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        async with Sessao() as sessao:
            s = await sessao.get(SessaoConta, token)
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
