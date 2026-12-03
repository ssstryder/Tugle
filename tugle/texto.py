"""Normalizacao de texto: titulos, respostas, generos e palavras vazias."""

from __future__ import annotations

import re
import unicodedata


def limpar_titulo(t: str) -> str:
    t = re.sub(
        r"\s*[\(\[][^\)\]]*(remaster|remix|ao vivo|live|version|vers[aã]o|edit|feat|ft\.|ac[uú]stic|acoustic|radio|bonus|demo)[^\)\]]*[\)\]]",
        "", t or "", flags=re.I,
    )
    return t.strip()


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t or "")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]", "", t.upper())


TRADUCAO_GENEROS = {
    "afrikanische musik": "Música africana",
    "brasilianische musik": "Música brasileira",
    "musique africaine": "Música africana",
    "musique brésilienne": "Música brasileira",
    "african music": "Música africana",
    "brazilian music": "Música brasileira",
    "singer & songwriter": "Singer-songwriter",
    "latin musik": "Música latina",
    "musique latine": "Música latina",
    "latin music": "Música latina",
    "música latina": "Música latina",
    "música africana": "Música africana",
    "música brasileira": "Música brasileira",
    "alternative": "Alternativa",
    "klassik": "Clássica",
    "classical": "Clássica",
    "filme/videospiele": "Filmes/Jogos",
    "films/games": "Filmes/Jogos",
    "kinder": "Infantil",
    "kids": "Infantil",
    "reggaeton": "Reggaeton",
}


def genero_traduzido(genero: str | None) -> str | None:
    if not genero:
        return genero
    return TRADUCAO_GENEROS.get(genero.strip().lower(), genero)


STOPWORDS_RESPOSTA = {
    "THE", "AN", "OF", "MY", "YOU", "YOUR", "I", "ME", "TO", "IN", "ON", "AND", "IS", "IT", "FOR", "WE", "BE",
    "A", "AS", "O", "OS", "UM", "UMA", "UNS", "UMAS",
    "DE", "DA", "DO", "DAS", "DOS", "EM", "NA", "NO", "NAS", "NOS",
    "E", "OU", "MAS", "SE", "QUE", "COM", "SEM", "POR", "PARA", "PRA",
    "NAO", "SIM", "JA", "SO", "AI", "LA", "CA", "AQUI", "ALI",
    "EU", "TU", "ELE", "ELA", "NOS", "VOS", "ELES", "ELAS", "TE", "ME", "SE",
    "MEU", "TEU", "SEU", "MINHA", "TUA", "SUA", "TEUS", "SEUS",
    "ESTE", "ESTA", "ESSE", "ESSA", "ISTO", "ISSO", "AQUELE", "AQUELA",
    "VOU", "VAI", "VAO", "ESTA", "ESTAO", "É", "ERA", "FOI", "SER", "ESTAR",
    "MAIS", "MENOS", "MUITO", "POUCO", "AO", "AOS", "PELO", "PELA",
    "ATE", "DESDE", "ENTAO", "ASSIM", "COMO", "QUANDO", "ONDE", "PORQUE",
}


def eh_stopword(palavra: str) -> bool:
    return normalizar(palavra) in STOPWORDS_RESPOSTA
