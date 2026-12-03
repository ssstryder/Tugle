<div align="center">

# Tugle

**Palavras cruzadas diárias com música portuguesa.**
Ouves um excerto, escreves o que reconheces, e as respostas cruzam-se numa grelha nova a cada meia-noite.

[**Jogar em tugle.pt →**](https://www.tugle.pt)

![Python 3.12](https://img.shields.io/badge/python-3.12-2A1B12?style=flat-square&logo=python&logoColor=F6E7C6)
![FastAPI](https://img.shields.io/badge/FastAPI-async-0F4A42?style=flat-square&logo=fastapi&logoColor=F6E7C6)
![Postgres · SQLite](https://img.shields.io/badge/Postgres%20%C2%B7%20SQLite-SQLAlchemy-C9381E?style=flat-square)
![Sem build step](https://img.shields.io/badge/frontend-sem%20build%20step-E5A419?style=flat-square)

<img src="docs/img/jogo-desktop.jpg" alt="O jogo no computador: a grelha do dia sobre o tabuleiro verde, com o gira-discos vermelho ao lado e a pista ativa" width="100%">

</div>

---

## O jogo

Cada entrada da grelha é uma música. Tocas no disco para ouvir alguns segundos, lês a pista ("“Peito”, dos anos 2010. Quem canta?") e escreves a resposta: o nome do artista, uma palavra do título… Quando a palavra fica certa, tranca sozinha e a capa do álbum aparece no centro do disco.

<table>
  <tr>
    <td width="33%"><img src="docs/img/jogo-movel.jpg" alt="O jogo no telemóvel, com o leitor fixo no topo"></td>
    <td width="33%"><img src="docs/img/vitoria-movel.jpg" alt="Ecrã de puzzle completo, com número do puzzle, ajudas, sequência e as capas das músicas"></td>
    <td width="33%"><img src="docs/img/guesser-movel.jpg" alt="O modo Guesser em modo escuro"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>No telemóvel</b> — o leitor fica fixo no topo e a grelha desliza até à casa ativa</sub></td>
    <td align="center"><sub><b>Puzzle completo</b> — sequência de dias e resultado para partilhar</sub></td>
    <td align="center"><sub><b>Guesser</b> — adivinha a música com um excerto que cresce a cada erro</sub></td>
  </tr>
</table>

### Funcionalidades

- 🎵 **Puzzle diário** — uma grelha nova à meia-noite (hora de Lisboa), com músicas que não se repetem durante 45 dias.
- 🔥 **Sequência de dias** — visível no topo e no início, com aviso quando ainda falta jogar hoje.
- 📤 **Resultado partilhável** — número do puzzle, emojis por palavra, ajudas usadas e sequência; no telemóvel abre a partilha nativa.
- 💡 **Check** — três níveis de ajuda: letra, palavra ou puzzle inteiro.
- 🗂️ **Arquivo** — todos os dias anteriores, num painel lateral.
- 🎚️ **Modos** — grelhas só com música nacional ou internacional, e por década.
- 🎧 **Guesser** — modo livre: adivinhar o título por um excerto que começa com meio segundo.
- 📺 **Stream** — versão para jogar em direto na Twitch, com deteção de respostas no chat e placar.
- 👤 **Contas e amigos** — o progresso e as estatísticas acompanham-te entre dispositivos.
- 🌗 **Modo claro e escuro**, pensado primeiro para telemóvel.

<details>
<summary><b>Mais capturas</b> — página inicial e modo Stream</summary>
<br>

<img src="docs/img/inicio-desktop.jpg" alt="Página inicial: capa de LP verde com arcos dos anos 70 e um disco a sair" width="100%">

<img src="docs/img/stream-desktop.jpg" alt="Modo Stream: configuração do jogo com ligação ao chat da Twitch" width="100%">

</details>

---

## Como funciona

O Tugle **não é um site estático**: precisa de um servidor Python a correr, por três razões.

1. Os links de excerto da Deezer expiram — o servidor pede um link fresco a cada reprodução.
2. A grelha nova à meia-noite é gerada por um agendador.
3. O catálogo de músicas cresce com o tempo numa base de dados.

```
                ┌──────────────────────────┐
  browser  ───▶ │  FastAPI  (tugle/app.py) │ ───▶  API Deezer / iTunes
 (HTML+JS)      │  • rotas/   • agendador  │        (pesquisa e excertos)
                │  • puzzle   • grelha     │
                └────────────┬─────────────┘
                             │ SQLAlchemy async + Alembic
                             ▼
                    Postgres (produção) · SQLite (local)
```

| Pasta / ficheiro | O que faz |
|---|---|
| [`tugle/`](tugle) | O backend, um módulo por área: `app.py` (arranque, agendador, middlewares), `rotas/` (endpoints), `puzzle.py` (montagem do puzzle), `grelha.py` (gerador de palavras cruzadas), `deezer.py`, `db.py` (modelos), `artistas.py`, `limites.py` (limite de pedidos). |
| [`backend.py`](backend.py) | Ponto de entrada (`from tugle.app import app`). |
| [`migrations/`](migrations) | Migrações do esquema da base de dados (Alembic), aplicadas sozinhas no arranque. |
| `*.html` + [`static/`](static) | As páginas (início, jogo, Guesser, Stream). HTML, CSS e JS simples, sem build step. [`static/css/vinil.css`](static/css/vinil.css) tem as cores, fontes e temas partilhados. |
| [`tests/`](tests) | Testes do backend (pytest), sem rede. |

**O catálogo** vive na tabela `faixas` e nunca é esvaziado: cada faixa usada fica marcada, para não voltar a sair antes de 45 dias. **Os artistas** estão numa lista fixa em [`tugle/artistas.py`](tugle/artistas.py), só com quem canta predominantemente em português; o resto do sistema reage sozinho a qualquer alteração.

---

## Correr localmente

Precisa de Python 3.12.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
fastapi dev backend.py
```

Abre <http://localhost:8000>. Na primeira vez demora um pouco mais: o servidor vai à Deezer construir o catálogo inicial antes de responder. Sem `DATABASE_URL`, usa um ficheiro SQLite local (`tugle.db`).

### Variáveis de ambiente

| Variável | Para quê | Por omissão |
|---|---|---|
| `DATABASE_URL` | Base de dados. Aceita a morada de Postgres tal como a dão a Neon, a Supabase ou a Render. | `sqlite+aiosqlite:///tugle.db` |
| `ADMIN_KEY` | Protege as rotas de administração (regenerar o puzzle, limpar o catálogo), enviada no cabeçalho `X-Admin-Key`. Sem ela, essas rotas ficam fechadas. | — |

### Testes

```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

Cobrem o gerador de grelhas, a normalização de títulos, o calendário (Páscoa, datas festivas), o limitador de pedidos, as versões dos ficheiros estáticos e as migrações no arranque (contra ficheiros SQLite temporários). Não precisam de rede nem tocam no `tugle.db`.

---

## Base de dados e migrações

O esquema é gerido pelo [Alembic](https://alembic.sqlalchemy.org). **O servidor aplica sozinho as migrações em falta sempre que arranca**, por isso não há passos manuais no deploy. Uma base de dados de antes do Alembic (sem a tabela `alembic_version`) é reconhecida no primeiro arranque: o servidor acerta o que faltar, marca-a como revisão `0001` e segue a partir daí, sem apagar nem recriar nada.

Para mudar o esquema:

1. Altera os modelos em [`tugle/db.py`](tugle/db.py).
2. Garante que a base de dados local está atualizada (basta ter arrancado o servidor uma vez, ou `alembic upgrade head`).
3. Gera a migração com o número seguinte:

   ```bash
   alembic revision --autogenerate -m "descricao curta" --rev-id 0002
   ```

4. Revê o ficheiro criado em `migrations/versions/`. O autogenerate não apanha tudo: mudar o nome de uma coluna aparece como apagar + criar, e uma coluna `NOT NULL` nova numa tabela com dados precisa de `server_default`.
5. Faz commit da migração junto com a alteração ao modelo. No próximo arranque é aplicada.

`alembic current` mostra em que revisão está a base de dados. Os testes falham se os modelos e as migrações deixarem de bater certo.

---

## Publicar

O GitHub Pages não serve (não corre Python). O site está na [Render](https://render.com):

- **Build:** `pip install -r requirements.txt`
- **Start:** `uvicorn backend:app --host 0.0.0.0 --port $PORT`
- **Base de dados:** Postgres, com `DATABASE_URL` definida no serviço. Sem uma base de dados persistente, o catálogo e o progresso das contas desaparecem a cada deploy.

Os links para CSS e JS levam uma versão automática (`?v=<hash>`), por isso um deploy novo nunca mistura HTML novo com ficheiros antigos em cache.

---

<div align="center">

Feito com AI. Ideias, correções ou problemas: [**@tiagodlcantante**](https://instagram.com/tiagodlcantante) no Instagram.

</div>
