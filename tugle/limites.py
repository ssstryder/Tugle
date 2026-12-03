"""Limitador de pedidos em memoria, IP real do cliente e a chave de
administracao — as dependencias que protegem as rotas."""

from __future__ import annotations

import secrets
import time
from collections import defaultdict, deque

from fastapi import Header, HTTPException, Request

from tugle.config import CHAVE_ADMIN


async def exigir_chave_admin(x_admin_key: str | None = Header(None)) -> None:
    """Protege endpoints que alteram ou apagam dados (regenerar puzzle,
    limpar catálogo). Sem ADMIN_KEY configurada no servidor, estas rotas
    ficam sempre fechadas — falha em segurança, não em conveniência.
    A chave vai num cabeçalho (X-Admin-Key), não no URL — assim não fica
    gravada no histórico do browser nem nos logs de acesso do servidor."""
    if not CHAVE_ADMIN:
        raise HTTPException(500, "ADMIN_KEY não está configurada no servidor.")
    if not x_admin_key or not secrets.compare_digest(x_admin_key.encode(), CHAVE_ADMIN.encode()):
        raise HTTPException(401, "Chave de administração inválida ou em falta (cabeçalho X-Admin-Key).")


_PEDIDOS_POR_CHAVE: dict[str, deque[float]] = defaultdict(deque)
_ULTIMA_LIMPEZA = 0.0
_INTERVALO_LIMPEZA = 600  # segundos
_JANELA_MAXIMA = 3600  # nenhum limitador usa janela maior do que isto


def _limpar_chaves_antigas(agora: float) -> None:
    """Apaga as chaves (IPs) sem pedidos recentes. Sem isto o dicionário
    guardava uma entrada por cada IP que alguma vez visitou o site e ia
    crescendo até o processo reiniciar."""
    global _ULTIMA_LIMPEZA
    if agora - _ULTIMA_LIMPEZA < _INTERVALO_LIMPEZA:
        return
    _ULTIMA_LIMPEZA = agora
    for chave in [c for c, h in _PEDIDOS_POR_CHAVE.items() if not h or h[-1] < agora - _JANELA_MAXIMA]:
        del _PEDIDOS_POR_CHAVE[chave]


def limite_excedido(chave: str, maximo: int, janela_segundos: int) -> bool:
    """Sim/não: esta chave (ex.: 'personalizado:1.2.3.4') já fez pedidos
    a mais dentro da janela de tempo. Guarda tudo em memória — chega bem
    para um único processo como este; não sobrevive a reinícios, o que é
    aceitável para um limitador de abuso, não para nada crítico."""
    agora = time.time()
    _limpar_chaves_antigas(agora)
    historico = _PEDIDOS_POR_CHAVE[chave]
    while historico and historico[0] < agora - janela_segundos:
        historico.popleft()
    if len(historico) >= maximo:
        return True
    historico.append(agora)
    return False


def ip_do_cliente(request: Request) -> str:
    """IP real de quem fez o pedido. Em produção (Render) a app está atrás
    de um proxy, por isso request.client.host é o IP do proxy e não o do
    jogador — todos partilhariam o mesmo limite. O proxy acrescenta o IP
    que viu no fim de X-Forwarded-For; usamos a última entrada (as
    anteriores podem ser inventadas pelo próprio cliente)."""
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        ultimo = encaminhado.split(",")[-1].strip()
        if ultimo:
            return ultimo
    return request.client.host if request.client else "desconhecido"


async def limitar_puzzle_stream(request: Request) -> None:
    ip = ip_do_cliente(request)
    if limite_excedido(f"stream:{ip}", maximo=20, janela_segundos=300):
        raise HTTPException(429, "Demasiados pedidos em pouco tempo. Espera um pouco antes de gerares outro jogo.")


async def limitar_jogador(request: Request) -> None:
    ip = ip_do_cliente(request)
    if limite_excedido(f"jogador:{ip}", maximo=30, janela_segundos=300):
        raise HTTPException(429, "Demasiados pedidos em pouco tempo.")


async def limitar_guesser(request: Request) -> None:
    """Mais folgado que o do stream: aqui cada ronda são vários pedidos
    (nova música, tentativas, revelar) e o modo é de jogo contínuo."""
    ip = ip_do_cliente(request)
    if limite_excedido(f"guesser:{ip}", maximo=150, janela_segundos=300):
        raise HTTPException(429, "Demasiados pedidos em pouco tempo. Espera um pouco.")


async def limitar_conta(request: Request) -> None:
    ip = ip_do_cliente(request)
    # mais apertado do que o limitador geral — são endpoints com password
    if limite_excedido(f"conta:{ip}", maximo=10, janela_segundos=300):
        raise HTTPException(429, "Demasiadas tentativas em pouco tempo. Espera uns minutos.")


async def limitar_progresso(request: Request) -> None:
    ip = ip_do_cliente(request)
    if limite_excedido(f"progresso:{ip}", maximo=60, janela_segundos=300):
        raise HTTPException(429, "Demasiados pedidos em pouco tempo.")


async def limitar_verificacao(request: Request) -> None:
    """Confirmar palavras e pedir ajudas: um puzzle são umas dezenas de
    pedidos, mas tentar letra a letra às cegas fica travado."""
    ip = ip_do_cliente(request)
    if limite_excedido(f"verificar:{ip}", maximo=240, janela_segundos=300):
        raise HTTPException(429, "Demasiadas tentativas em pouco tempo. Espera um pouco.")
