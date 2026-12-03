"""Base de dados: modelos SQLAlchemy, motor assincrono e fabrica de sessoes.

O esquema e gerido pelo Alembic (pasta migrations/): qualquer alteracao a
estes modelos precisa de uma migracao nova — ver o README."""

from __future__ import annotations

from sqlalchemy import JSON, Integer, String
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from tugle.config import BASE_DE_DADOS, _connect_args


class Base(DeclarativeBase):
    pass


class Faixa(Base):
    """O catálogo. Cresce com o tempo — nunca se apaga uma linha daqui,
    só se marca quando foi usada, para não repetir cedo demais."""
    __tablename__ = "faixas"
    id: Mapped[str] = mapped_column(String, primary_key=True)   # id da faixa na Deezer
    titulo: Mapped[str] = mapped_column(String)
    artista: Mapped[str] = mapped_column(String)
    album: Mapped[str] = mapped_column(String, default="")
    capa: Mapped[str] = mapped_column(String, default="")
    audio_origem: Mapped[str] = mapped_column(String)
    genero: Mapped[str] = mapped_column(String, default="")
    decada: Mapped[int | None] = mapped_column(Integer, nullable=True)
    adicionada_em: Mapped[str] = mapped_column(String)
    ultima_utilizacao: Mapped[str | None] = mapped_column(String, nullable=True)
    # O "rank" da Deezer: quanto maior, mais tocada. Não é o número de streams
    # (a Deezer não o publica), mas é a única medida de popularidade a que
    # temos acesso e serve para separar os êxitos do resto do catálogo.
    # Zero significa "ainda não sabemos" — as faixas guardadas antes desta
    # coluna existir ficam assim até correr /catalogo/popularidade.
    popularidade: Mapped[int] = mapped_column(Integer, default=0)


class PuzzleGuardado(Base):
    __tablename__ = "puzzles"
    data: Mapped[str] = mapped_column(String, primary_key=True)  # AAAA-MM-DD
    conteudo: Mapped[dict] = mapped_column(JSON)


class Jogador(Base):
    """Estatísticas públicas e leves para comparação entre amigos — sem
    contas, sem password. Cada pessoa tem um código curto gerado no
    próprio dispositivo (guardado em localStorage) que pode partilhar;
    quem tiver o código consegue ver as estatísticas, tal como um
    perfil público de jogo. Não guarda nada sensível."""
    __tablename__ = "jogadores"
    codigo: Mapped[str] = mapped_column(String, primary_key=True)
    nome: Mapped[str] = mapped_column(String, default="Jogador")
    total: Mapped[int] = mapped_column(Integer, default=0)
    sem_ajuda: Mapped[int] = mapped_column(Integer, default=0)
    streak: Mapped[int] = mapped_column(Integer, default=0)
    atualizado_em: Mapped[str] = mapped_column(String, default="")
    # sha256 (hex) do segredo entregue ao dispositivo na primeira escrita
    # deste código. Sem ele (ou sem a sessão da conta ligada ao código) não
    # se pode alterar o jogador nem as amizades dele. Nulo nos jogadores
    # anteriores a isto e nos criados por uma conta — ver rotas/jogadores.py.
    segredo_hash: Mapped[str | None] = mapped_column(String, nullable=True)


class Amizade(Base):
    """Uma direcção de uma amizade. Cada amizade guarda duas linhas
    (A→B e B→A), criadas e apagadas sempre em conjunto, para que quem
    adiciona apareça também na lista de quem foi adicionado. Ao contrário
    da versão antiga, que só vivia no localStorage de cada dispositivo,
    isto sobrevive a mudar de browser e é igual dos dois lados."""
    __tablename__ = "amizades"
    codigo: Mapped[str] = mapped_column(String, primary_key=True)
    amigo: Mapped[str] = mapped_column(String, primary_key=True)
    criada_em: Mapped[str] = mapped_column(String, default="")


class Conta(Base):
    """Conta real (email + password), para a identidade e o código
    sobreviverem a limpar o browser ou mudar de dispositivo — ao
    contrário do código simples do Jogador, que só vive no localStorage
    de um aparelho. Uma conta está sempre ligada a um código de Jogador,
    reaproveitando as estatísticas e a lista de amigos já existentes."""
    __tablename__ = "contas"
    email: Mapped[str] = mapped_column(String, primary_key=True)
    senha_hash: Mapped[str] = mapped_column(String)
    nome: Mapped[str] = mapped_column(String, default="Jogador")
    codigo: Mapped[str] = mapped_column(String)
    criada_em: Mapped[str] = mapped_column(String, default="")


class SessaoConta(Base):
    """Um token de sessão simples (não é JWT) — basta gerar um valor
    aleatório imprevisível e guardá-lo; o cliente manda-o de volta no
    cabeçalho Authorization. Apagar a linha equivale a terminar sessão."""
    __tablename__ = "sessoes_conta"
    token: Mapped[str] = mapped_column(String, primary_key=True)
    email: Mapped[str] = mapped_column(String)
    criada_em: Mapped[str] = mapped_column(String, default="")


class ProgressoConta(Base):
    """O progresso de um puzzle específico (respostas na grelha, se levou
    ajuda, etc.), ligado a uma conta — para abrires noutro dispositivo e
    continuares exatamente onde ficaste. Uma linha por (conta, puzzle)."""
    __tablename__ = "progresso_conta"
    email: Mapped[str] = mapped_column(String, primary_key=True)
    puzzle_id: Mapped[str] = mapped_column(String, primary_key=True)
    conteudo: Mapped[dict] = mapped_column(JSON)
    concluido: Mapped[bool] = mapped_column(default=False)
    sem_ajuda: Mapped[bool | None] = mapped_column(nullable=True)
    atualizado_em: Mapped[str] = mapped_column(String, default="")


engine = create_async_engine(BASE_DE_DADOS, connect_args=_connect_args)
Sessao = async_sessionmaker(engine, expire_on_commit=False)
