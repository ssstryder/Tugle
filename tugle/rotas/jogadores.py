"""Estatisticas publicas de jogador (por codigo) e amizades entre codigos.

Ler e publico (quem tem o codigo ve as estatisticas). Escrever — nome,
estatisticas, amizades — exige provar que o codigo e teu: ou o segredo que
o servidor entregou a este dispositivo na primeira escrita (cabecalho
X-Jogador-Segredo), ou a sessao da conta ligada ao codigo (Authorization:
Bearer). Os codigos que ja existiam antes do segredo ficam com o do
primeiro dispositivo que voltar a escrever neles (confianca no primeiro uso)."""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tugle.db import Amizade, Conta, Jogador, Sessao
from tugle.limites import limitar_jogador
from tugle.nomes import limpar_nome
from tugle.rotas.contas import resolver_conta

router = APIRouter()


# ------------------------------------------------------------- autorização

def _hash_segredo(segredo: str) -> str:
    return hashlib.sha256(segredo.encode()).hexdigest()


async def _ligado_a_conta(sessao: AsyncSession, codigo: str) -> bool:
    resultado = await sessao.execute(select(Conta.email).where(Conta.codigo == codigo).limit(1))
    return resultado.first() is not None


async def _autorizar_escrita(
    sessao: AsyncSession, codigo: str, segredo: str | None, conta: Conta | None, agora: str,
) -> tuple[Jogador, str | None]:
    """Devolve o jogador (criado se ainda não existir) e, se acabou de ser
    gerado, o segredo novo para entregar ao cliente. Levanta 403 se o
    pedido não provar que o código é de quem o faz."""
    jogador = await sessao.get(Jogador, codigo)

    # 1. sessão da conta a que este código pertence
    if conta is not None and conta.codigo == codigo:
        if jogador is None:
            jogador = Jogador(codigo=codigo, atualizado_em=agora)
            sessao.add(jogador)
        return jogador, None

    # 2. o segredo deste dispositivo
    if jogador is not None and jogador.segredo_hash and segredo:
        if hmac.compare_digest(_hash_segredo(segredo), jogador.segredo_hash):
            return jogador, None

    # 3. confiança no primeiro uso: código novo, ou antigo ainda sem segredo
    #    e sem conta — fica de quem escrever primeiro
    if (jogador is None or not jogador.segredo_hash) and not await _ligado_a_conta(sessao, codigo):
        novo = secrets.token_urlsafe(24)
        if jogador is None:
            jogador = Jogador(codigo=codigo, atualizado_em=agora)
            sessao.add(jogador)
        jogador.segredo_hash = _hash_segredo(novo)
        return jogador, novo

    raise HTTPException(403, "Não tens permissão para alterar este código de jogador.")


async def _gravar(sessao: AsyncSession) -> None:
    """Dois primeiros pedidos ao mesmo tempo para o mesmo código novo
    tentam criar a mesma linha — o segundo perde e tenta outra vez."""
    try:
        await sessao.commit()
    except IntegrityError:
        await sessao.rollback()
        raise HTTPException(409, "Pedido em conflito com outro ao mesmo tempo. Tenta outra vez.")


def _resposta(segredo_novo: str | None) -> dict:
    return {"ok": True, "segredo": segredo_novo} if segredo_novo else {"ok": True}


# ------------------------------------------------------------- jogador

class DadosJogador(BaseModel):
    nome: str = "Jogador"
    total: int = 0
    sem_ajuda: int = 0
    streak: int = 0


@router.post("/jogador/{codigo}")
async def guardar_jogador(
    codigo: str,
    dados: DadosJogador,
    x_jogador_segredo: str | None = Header(None),
    conta: Conta | None = Depends(resolver_conta),
    _: None = Depends(limitar_jogador),
) -> dict:
    codigo = _validar_codigo(codigo)
    nome = limpar_nome(dados.nome)
    agora = dt.datetime.now(dt.timezone.utc).isoformat()
    async with Sessao() as sessao:
        jogador, segredo_novo = await _autorizar_escrita(sessao, codigo, x_jogador_segredo, conta, agora)
        jogador.nome = nome
        jogador.total = max(0, dados.total)
        jogador.sem_ajuda = max(0, dados.sem_ajuda)
        jogador.streak = max(0, dados.streak)
        jogador.atualizado_em = agora
        await _gravar(sessao)
    return _resposta(segredo_novo)


@router.get("/jogador/{codigo}")
async def obter_jogador(codigo: str, _: None = Depends(limitar_jogador)) -> dict:
    codigo = codigo.strip().upper()
    async with Sessao() as sessao:
        jogador = await sessao.get(Jogador, codigo)
    if not jogador:
        raise HTTPException(404, "Não existe nenhum jogador com este código.")
    return {
        "codigo": jogador.codigo,
        "nome": jogador.nome,
        "total": jogador.total,
        "sem_ajuda": jogador.sem_ajuda,
        "streak": jogador.streak,
    }


# ------------------------------------------------------------- amizades

def _validar_codigo(codigo: str) -> str:
    codigo = (codigo or "").strip().upper()
    if not (4 <= len(codigo) <= 12) or not codigo.isalnum():
        raise HTTPException(400, "Código inválido — usa entre 4 e 12 letras/números.")
    return codigo


class DadosAmizade(BaseModel):
    codigo: str
    amigo: str


@router.post("/amizade")
async def criar_amizade(
    dados: DadosAmizade,
    x_jogador_segredo: str | None = Header(None),
    conta: Conta | None = Depends(resolver_conta),
    _: None = Depends(limitar_jogador),
) -> dict:
    """Cria as duas direcções de uma vez. Quem adiciona passa a aparecer
    na lista de quem foi adicionado, e vice-versa."""
    codigo = _validar_codigo(dados.codigo)
    amigo = _validar_codigo(dados.amigo)
    if codigo == amigo:
        raise HTTPException(400, "Esse é o teu próprio código.")
    agora = dt.datetime.now(dt.timezone.utc).isoformat()
    async with Sessao() as sessao:
        # o outro jogador tem de existir; o próprio é criado se ainda não existir
        # (na autorização), para nunca ficar uma amizade a apontar para um
        # código sem linha
        if not await sessao.get(Jogador, amigo):
            raise HTTPException(404, "Não existe nenhum jogador com este código.")
        _, segredo_novo = await _autorizar_escrita(sessao, codigo, x_jogador_segredo, conta, agora)
        for a, b in ((codigo, amigo), (amigo, codigo)):
            if not await sessao.get(Amizade, (a, b)):
                sessao.add(Amizade(codigo=a, amigo=b, criada_em=agora))
        await _gravar(sessao)
    return _resposta(segredo_novo)


@router.delete("/amizade")
async def apagar_amizade(
    dados: DadosAmizade,
    x_jogador_segredo: str | None = Header(None),
    conta: Conta | None = Depends(resolver_conta),
    _: None = Depends(limitar_jogador),
) -> dict:
    """Apaga as duas direcções — se um remove o outro, deixam de se ver
    mutuamente. É o preço de a lista ser simétrica."""
    codigo = _validar_codigo(dados.codigo)
    amigo = _validar_codigo(dados.amigo)
    agora = dt.datetime.now(dt.timezone.utc).isoformat()
    async with Sessao() as sessao:
        _, segredo_novo = await _autorizar_escrita(sessao, codigo, x_jogador_segredo, conta, agora)
        await sessao.execute(
            delete(Amizade).where(
                Amizade.codigo.in_([codigo, amigo]),
                Amizade.amigo.in_([codigo, amigo]),
            )
        )
        await _gravar(sessao)
    return _resposta(segredo_novo)


@router.get("/amizade/{codigo}")
async def listar_amizades(codigo: str, _: None = Depends(limitar_jogador)) -> list[dict]:
    """A lista de amigos já com as estatísticas de cada um, para o
    cliente só precisar de um pedido em vez de um por amigo."""
    codigo = _validar_codigo(codigo)
    async with Sessao() as sessao:
        resultado = await sessao.execute(
            select(Amizade.amigo).where(Amizade.codigo == codigo)
        )
        codigos = list(resultado.scalars().all())
        if not codigos:
            return []
        resultado = await sessao.execute(
            select(Jogador).where(Jogador.codigo.in_(codigos))
        )
        jogadores = {j.codigo: j for j in resultado.scalars().all()}
    return [
        {
            "codigo": c,
            "nome": jogadores[c].nome if c in jogadores else c,
            "total": jogadores[c].total if c in jogadores else 0,
            "sem_ajuda": jogadores[c].sem_ajuda if c in jogadores else 0,
            "streak": jogadores[c].streak if c in jogadores else 0,
        }
        for c in codigos
    ]
