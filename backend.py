"""
Tugle — servidor do jogo diário, com catálogo próprio de músicas.

Em vez de ir buscar músicas à Deezer e esquecê-las no dia seguinte, este
servidor mantém uma tabela `faixas` que cresce com o tempo: cada dia que
precisa de mais candidatos explora mais alguns artistas, guarda o que
encontra (título, artista, capa, áudio, género, década) e evita repetir uma
faixa usada nos últimos 45 dias.

O código vive no pacote `tugle/` (uma área por módulo); este ficheiro é só
o ponto de entrada, para os comandos de sempre continuarem a funcionar.

Instalar e correr localmente:
    python3.12 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    fastapi dev backend.py

Produção (systemd, Render, etc.):
    uvicorn backend:app --host 0.0.0.0 --port 8000
"""

from tugle.app import app

__all__ = ["app"]
