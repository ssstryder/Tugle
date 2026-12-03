# Tugle

Palavras cruzadas diárias com música portuguesa. Ouves um excerto, escreves o que reconheces, as respostas cruzam-se numa grelha nova a cada meia-noite.

**→ [Ver o site](https://www.tugle.pt)**

---

## Como é

- **Início** — ecrã de entrada, só com o botão Começar.
- **Jogar** — a grelha do dia, com um disco de vinil a tocar o excerto e uma pista de texto (artista, década, género) para cada entrada.
- **Editor** — pesquisa músicas na Deezer/iTunes e monta puzzles à mão.
- **Check** — três níveis de ajuda (Letra / Palavra / Puzzle inteiro).
- **Arquivo** — dias anteriores, num painel lateral.

---

## Por dentro

Diferente do Tierlist-Cubinho, isto **não é estático** — precisa de um servidor Python a correr a sério, por três razões: os links de excerto da Deezer expiram (o servidor pede um link fresco a cada reprodução), a grelha nova à meia-noite precisa de algo a correr sozinho, e o catálogo de músicas cresce ao longo do tempo numa base de dados.

| | |
|---|---|
| **`tugle/`** | FastAPI + SQLite/Postgres (SQLAlchemy async), um módulo por área: `app.py` (arranque, agendador, middlewares), `rotas/` (os endpoints), `puzzle.py`, `grelha.py`, `deezer.py`, `db.py` (modelos), `artistas.py`, etc. Gera o puzzle diário, mantém o catálogo, serve o áudio e a própria página. |
| **`backend.py`** | Só o ponto de entrada (`from tugle.app import app`), para `uvicorn backend:app` e `fastapi dev backend.py` continuarem iguais. |
| **`migrations/`** | Migrações do esquema da base de dados (Alembic). |
| **`tugle.html`** | O jogo — HTML/CSS/JS num único ficheiro, sem build step. |
| **`inicio.html`** | Página de entrada. |
| **Catálogo** | Tabela `faixas`, guardada em `tugle.db`, nunca esvaziada — só marca quando uma música já saiu, para não repetir antes de 45 dias. |
| **Artistas** | Lista fixa em `tugle/artistas.py` (`ARTISTAS`), só cantores em português, a maioria bem conhecidos. |

## Correr localmente

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
fastapi dev backend.py
```

Abre `http://localhost:8000`. Na primeira vez demora um pouco mais — o servidor vai à Deezer construir o catálogo inicial antes de responder.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

Cobrem as funções puras do pacote `tugle` (grelha, normalização, Páscoa, limitador de pedidos) e as migrações no arranque (contra ficheiros SQLite temporários) — não precisam de rede nem tocam no `tugle.db`.

## Base de dados e migrações

O esquema da base de dados é gerido pelo [Alembic](https://alembic.sqlalchemy.org) (pasta `migrations/`). **O servidor aplica sozinho as migrações em falta sempre que arranca** — não há nenhum passo manual no deploy. Uma base de dados antiga, de antes do Alembic (sem a tabela `alembic_version`), é reconhecida no primeiro arranque: o servidor acerta o que faltar (a coluna `faixas.popularidade`), marca-a como revisão `0001` e segue a partir daí, sem apagar nem recriar nada.

Para mudar o esquema (acrescentar uma coluna, uma tabela, …):

1. Altera os modelos em `tugle/db.py`.
2. Garante que a tua base de dados local está atualizada (basta ter arrancado o servidor uma vez, ou `alembic upgrade head`).
3. Gera a migração, com o número seguinte:

   ```bash
   alembic revision --autogenerate -m "descricao curta" --rev-id 0002
   ```

4. Revê o ficheiro criado em `migrations/versions/` — o autogenerate não apanha tudo (ex.: mudanças de nome de colunas aparecem como apagar + criar). Uma coluna `NOT NULL` nova numa tabela com dados precisa de `server_default`.
5. Faz commit da migração juntamente com a alteração ao modelo. No próximo arranque (local ou na Render) é aplicada.

O `alembic` usa a mesma `DATABASE_URL` que o servidor (sem ela, o `tugle.db` local). `alembic current` mostra em que revisão está a base de dados; `python -m pytest tests` falha se os modelos e as migrações deixarem de bater certo.

## Publicar

O GitHub Pages não serve para isto (não corre Python). Este repositório liga-se à [Render](https://render.com):

- Build: `pip install -r requirements.txt`
- Start: `uvicorn backend:app --host 0.0.0.0 --port $PORT`
- Disco persistente montado, com a variável de ambiente `DATABASE_URL` a apontar para lá — sem isso, o catálogo desaparece a cada deploy.

## Adicionar ou remover artistas

A lista está em `tugle/artistas.py`, na variável `ARTISTAS`. Só nomes que cantem predominantemente em português — o resto do sistema (pesquisa de faixas, catálogo, geração da grelha) reage sozinho a qualquer alteração.

---

Feito com AI. Ideias, correções, ou problemas: [**@tiagodlcantante**](https://instagram.com/tiagodlcantante) no Instagram.
