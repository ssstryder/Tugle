"""Listas de artistas, ids fixos na Deezer e musicas confirmadas."""

from __future__ import annotations

import datetime as dt
import random

from tugle.texto import normalizar


ARTISTAS = [
    # fado
    "Amália Rodrigues", "Mariza", "Carminho", "Ana Moura",
    "Gisela João", "Cuca Roseta", "Raquel Tavares", "Sara Correia",
    # rock e indie
    "Zeca Afonso", "Sérgio Godinho", "Rui Veloso",
    "Xutos & Pontapés", "GNR", "Ornatos Violeta",
    "Pedro Abrunhosa",
    "Capitão Fausto", "Toranja", "Delfins", "D'ZRT", "Anjos",
    # hip-hop, R&B, kizomba, trap
    "Da Weasel", "Slow J", "Plutónio", "Papillon", "Dino D'Santiago",
    "Mishlawi", "Bispo", "Boss AC", "Regula", "Piruka", "Expensive Soul",
    "Toy", "Mizzy Miles", "Nga", "Karetus", "The Gift",
    "Sara Tavares", "Julinho KSD", "Nenny", "Sam The Kid", "Valete",
    "Dealema", "Mundo Segundo", "ProfJam", "HMB", "Wet Bed Gang",
    "Buraka Som Sistema", "Calema", "Anselmo Ralph",
    "C4 Pedro", "Ivandro", "Agir",
    "T-Rex", "D.A.M.A", "Buba Espinho", "Chico da Tina", "GROGNation",
    "Nininho Vaz Maia", "Gama WNTD", "ATOA", "LON3R JOHNY", "Dama",
    "9 Miller", "Hollyhood", "Dillaz", "Richie Campbell",
    # pop
    "Salvador Sobral", "Bárbara Tinoco", "Diogo Piçarra",
    "Aurea", "Ana Bacalhau", "Miguel Araújo", "David Carreira",
    "Fernando Daniel", "Marisa Liz", "Cláudia Pascoal",
    "Iolanda", "Bárbara Bandeira", "Blaya", "Mafalda Veiga", "Rita Guerra",
    "Van Zee", "Carolina Deslandes", "MARO", "NAPA", "Vizinhos",
    "Soraia Ramos", "Pedro Mafama",
    # pimba (muito popular em Portugal, apesar de tudo)
    "Quim Barreiros", "Tony Carreira", "Emanuel", "Ana Malhoa",
    "Marco Paulo",
    # outros
    "Isak", "Zigarro", "Armando Teles",
    # nova geração (rap, trap, drill)
    "Waze", "Kappa Jotta", "Lhast", "GSON", "Deezy", "Yuri NR5",
    "Sippinpurpp", "Bluay", "Jimmy P", "Virgul",
    # nova geração (pop)
    "Murta", "Rita Rocha", "Syro", "Nena", "Mimicat",
    "Ivo Lucas", "Nuno Ribeiro", "Sara Carreira", "Domingues",
]


ARTISTAS_INTERNACIONAIS = [
    # pop / r&b
    "Taylor Swift", "Ed Sheeran", "Adele", "Bruno Mars", "The Weeknd",
    "Beyoncé", "Drake", "Rihanna", "Dua Lipa", "Ariana Grande",
    "Billie Eilish", "Justin Bieber", "Michael Jackson", "Katy Perry",
    "Lady Gaga", "Post Malone", "Harry Styles", "Olivia Rodrigo", "SZA",
    "Sia", "Sam Smith", "Mariah Carey", "Celine Dion", "Britney Spears",
    "Christina Aguilera", "Usher", "Alicia Keys", "John Legend",
    "Charlie Puth", "Shawn Mendes", "Camila Cabello", "Selena Gomez",
    "Miley Cyrus", "Doja Cat", "Lizzo", "Chris Brown", "Frank Ocean",
    "Madonna", "George Michael", "BTS", "Blackpink",
    "Sabrina Carpenter", "Chappell Roan", "Tate McRae", "Benson Boone",
    "Gracie Abrams", "Teddy Swims", "Alex Warren", "Lana Del Rey", "ROSÉ",
    "Jung Kook", "Stray Kids", "PinkPantheress",
    # rock
    "Coldplay", "Imagine Dragons", "Queen", "The Beatles", "Metallica",
    "Linkin Park", "Red Hot Chili Peppers", "Foo Fighters", "Radiohead",
    "U2", "Elton John", "David Bowie", "Prince", "Amy Winehouse",
    "Ozzy Osbourne", "Nirvana", "Guns N' Roses", "AC/DC", "Pink Floyd",
    "Led Zeppelin", "The Rolling Stones", "Fleetwood Mac", "Green Day",
    "Arctic Monkeys", "Twenty One Pilots", "Panic! At The Disco",
    "My Chemical Romance", "Muse", "The Killers", "OneRepublic",
    # hip-hop / rap
    "Eminem", "Kendrick Lamar", "Kanye West", "Jay-Z", "Nicki Minaj",
    "Travis Scott", "Cardi B", "Lil Wayne", "Snoop Dogg", "Dr. Dre",
    "Tyler, The Creator", "J. Cole", "Future", "Megan Thee Stallion",
    "Central Cee", "21 Savage", "Metro Boomin", "Ice Spice", "Lil Nas X",
    # latina
    "Bad Bunny", "Shakira", "Rosalía", "J Balvin", "Karol G", "Maluma",
    "Daddy Yankee", "Ozuna", "Enrique Iglesias", "Ricky Martin",
    "Luis Fonsi", "Anitta",
    "Feid", "Rauw Alejandro", "Myke Towers", "Peso Pluma", "Quevedo",
    "Aitana",
    # eletrónica
    "Daft Punk", "Calvin Harris", "David Guetta", "Avicii", "Marshmello",
    "Martin Garrix", "Tiësto",
    # clássicos
    "Elvis Presley", "Bob Marley", "Stevie Wonder", "Whitney Houston",
    "Bee Gees", "ABBA", "Maroon 5",
]


def eh_internacional(artista: str) -> bool:
    return normalizar(artista) in {normalizar(a) for a in ARTISTAS_INTERNACIONAIS}


def todos_os_artistas() -> list[str]:
    return ARTISTAS + ARTISTAS_INTERNACIONAIS


def artistas_do_dia(data: dt.date, quantos: int, lista: list[str] | None = None) -> list[str]:
    lista = lista if lista is not None else ARTISTAS
    aleatorio = random.Random(data.isoformat())
    return aleatorio.sample(lista, min(quantos, len(lista)))


# Alguns nomes são ambíguos na pesquisa da Deezer (há homónimos noutros
# países) — para estes, usa-se sempre o id exato em vez de confiar na busca.
IDS_ARTISTA_DEEZER: dict[str, int] = {
    "Agir": 665993,  # o português (Bernardo Costa) — não o rapper alemão do mesmo nome
    # O rapper da Linha de Sintra (Daniel Benjamim) — não a banda glam rock
    # britânica do Marc Bolan, que na Deezer se escreve "T. Rex". Este caso
    # não é apanhado pela verificação de nome exato mais abaixo: o normalizar()
    # tira a pontuação toda, por isso "T-Rex" e "T. Rex" ficam ambos "TREX".
    # Sem o id fixo, ganha sempre o britânico, que é muito mais pesquisado.
    "T-Rex": 14046289,
    # O cantor pimba (Américo Monteiro) — na Deezer há dezenas de "Emanuel"
    # com o nome escrito exatamente igual, por isso nem uma normalização mais
    # rigorosa resolveria: só o id distingue. Confirmado por ser o dono do
    # álbum "Esperança" e por ter Quim Barreiros e José Malhoa como
    # artistas semelhantes. Atenção ao id 2928, que é um caixote onde a
    # Deezer juntou uma banda post-hardcore americana e vários homónimos.
    "Emanuel": 381461551,
}


MUSICAS_CONHECIDAS: dict[str, list[str]] = {
    # Confirmadas por pesquisa fora da Deezer (Wikipédia, imprensa, etc.) —
    # não é o "top" da própria Deezer, que já vimos poder estar
    # contaminado por artistas homónimos. Lista pequena de propósito;
    # cresce aos poucos, artista a artista, à medida que se confirma.
    "Taylor Swift": [
        "Blank Space", "Shake It Off", "Love Story", "Anti-Hero",
    ],
    "Amália Rodrigues": [
        "Uma Casa Portuguesa", "Estranha Forma de Vida",
        "Povo Que Lavas no Rio", "Gaivota", "Coimbra",
    ],
    "Mariza": [
        "Chuva", "Ó Gente da Minha Terra", "Barco Negro",
        "Meu Fado Meu", "Maria Lisboa",
    ],
    "Zeca Afonso": [
        "Grândola, Vila Morena",
    ],
    "Carminho": [
        "Perdóname", "As Pedras da Minha Rua",
    ],
    "Ana Moura": [
        "Dia de Folga", "Desfado", "Andorinhas",
    ],
    "Gisela João": [
        "Sr. Extraterrestre",
    ],
    "Cuca Roseta": [
        "Rua do Capelão",
    ],
    "Raquel Tavares": [
        "Meu Amor de Longe",
    ],
    "Sara Correia": [
        "Chegou Tão Tarde", "Quero é Viver",
    ],
    "Sérgio Godinho": [
        "O Primeiro Dia", "É Terça-Feira", "Com um Brilhozinho nos Olhos",
    ],
    "Rui Veloso": [
        "Porto Sentido", "Chico Fininho",
    ],
    "Xutos & Pontapés": [
        "A Minha Casinha",
    ],
    "GNR": [
        "Dunas", "Pronúncia do Norte",
    ],
    "Ornatos Violeta": [
        "Ouvi Dizer", "A Dama do Sinal",
    ],
    "Pedro Abrunhosa": [
        "Momento", "Tudo o Que Eu Te Dou", "Não Desistas de Mim",
    ],
    "Capitão Fausto": [
        "Amanhã Tou Melhor", "Morro na Praia",
    ],
    "Toranja": [
        "Carta", "Fogo e Noite",
    ],
    "Delfins": [
        "A Baía de Cascais", "Sou Como Um Rio",
    ],
    "D'ZRT": [
        "Para Mim Tanto Me Faz", "Quero Voltar",
    ],
    "Anjos": [
        "Ficarei", "É o Amor",
    ],
    "Da Weasel": [
        "Re-Tratamento", "Força (Uma Página de História)", "Todagente",
    ],
    "Slow J": [
        "Só Queria Sorrir", "FAM", "Também Sonhar",
    ],
    "Plutónio": [
        "Meu Deus", "Cafeína",
    ],
    "Papillon": [
        "Sweet Spot", "Iminente",
    ],
    "Dino D'Santiago": [
        "Nu Bai",
    ],
    "Mishlawi": [
        "All Night", "Always On My Mind",
    ],
    "Bispo": [
        "Essa Saia", "NÓS2",
    ],
    "Boss AC": [
        "Sexta-Feira (Emprego Bom Já)", "Baza, Baza",
    ],
    "Regula": [
        "Casanova",
    ],
    "Piruka": [
        "Ca Bu Fla Ma Nau", "Se Eu Não Acordar Amanhã", "Salto Alto",
    ],
    "Expensive Soul": [
        "O Amor É Mágico", "13 Mulheres",
    ],
    "Toy": [
        "Sou Português",
    ],
    "Mizzy Miles": [
        "Europa", "Bênção",
    ],
    "Nga": [
        "Deus Me Perdoa",
    ],
    "Karetus": [
        "Future Is Now",
    ],
    "The Gift": [
        "Driving You Slow", "Primavera",
    ],
    "Sara Tavares": [
        "Chamar a Música", "Eu Sei",
    ],
    "Julinho KSD": [
        "Sentimento Safari", "Vivi Good",
    ],
    "Nenny": [
        "Sushi", "Bússola",
    ],
    "Sam The Kid": [
        "16/12/95", "Poetas de Karaoke",
    ],
    "Valete": [
        "Roleta Russa", "Anti-Herói",
    ],
    "Mundo Segundo": [
        "Bate Palmas",
    ],
    "ProfJam": [
        "Água de Coco", "Malibu",
    ],
    "HMB": [
        "O Amor É Assim",
    ],
    "Wet Bed Gang": [
        "Devia Ir", "Bairro",
    ],
    "Buraka Som Sistema": [
        "Sound of Kuduro", "Kalemba (Wegue Wegue)",
    ],
    "Calema": [
        "A Nossa Vez",
    ],
    "Anselmo Ralph": [
        "Não Me Toca",
    ],
    "C4 Pedro": [
        "Vamos Ficar Por Aqui",
    ],
    "Ivandro": [
        "Lua", "Como Tu", "Essa Saia",
    ],
    "Agir": [
        "Parte-me o Pescoço", "Wella",
    ],
    "T-Rex": [
        # Confirmadas na própria página do artista na Deezer (id 14046289),
        # cruzadas com os mais ouvidos no Spotify. "Tempo" fica de fora de
        # propósito: na Deezer está creditada ao Bispo/LON3R JOHNY com o
        # T-Rex como convidado, por isso não aparece como faixa dele.
        "Tinoni", "TA TUDO BEM", "VOLTA", "PRA MIM", "NORMAL", "UUUUHH",
    ],
    "D.A.M.A": [
        "Balada do Desajeitado", "Luísa",
    ],
    "Buba Espinho": [
        "Roubei-te um Beijo",
    ],
    "Chico da Tina": [
        "Ronaldo", "Resort",
    ],
    "GROGNation": [
        "Distante", "Dá-me Espaço",
    ],
    "Nininho Vaz Maia": [
        "E Agora",
    ],
    "Gama WNTD": [
        "Borboletas",
    ],
    "ATOA": [
        "Tu na Tua", "Distância",
    ],
    "LON3R JOHNY": [
        "DEATH NOTE",
    ],
    "9 Miller": [
        "Filho da Guida", "Limonada",
    ],
    "Hollyhood": [
        "Fácil", "Cobras e Ratazanas", "Miúda",
    ],
    "Dillaz": [
        "Alô", "Juvena",
    ],
    "Richie Campbell": [
        "Do You No Wrong", "That's How We Roll",
    ],
    "Salvador Sobral": [
        "Amar Pelos Dois",
    ],
    "Bárbara Tinoco": [
        "Antes Dela Dizer Que Sim", "Chamada Não Atendida",
    ],
    "Diogo Piçarra": [
        "Tu e Eu", "Monarquia", "Trevo",
    ],
    "Aurea": [
        "Busy for Me", "Okay Alright",
    ],
    "Ana Bacalhau": [
        "O Erro Mais Bonito",
    ],
    "Miguel Araújo": [
        "Os Maridos das Outras", "Dona Laura",
    ],
    "David Carreira": [
        "Esta Noite", "Ficamos Por Aqui",
    ],
    "Fernando Daniel": [
        "Voltas", "Se Eu",
    ],
    "Cláudia Pascoal": [
        "O Jardim",
    ],
    "Iolanda": [
        "Grito",
    ],
    "Bárbara Bandeira": [
        "Como Tu",
    ],
    "Blaya": [
        "Faz Gostoso",
    ],
    "Mafalda Veiga": [
        "Planície",
    ],
    "Rita Guerra": [
        "Deixa-me Sonhar (Só Mais Uma Vez)",
    ],
    "Van Zee": [
        "Tempo", "Alma Nua",
    ],
    "Carolina Deslandes": [
        "A Vida Toda", "Avião de Papel",
    ],
    "MARO": [
        "Saudade, Saudade",
    ],
    "NAPA": [
        "Deslocado",
    ],
    "Vizinhos": [
        "Pôr do Sol", "Pobre Ex-Namorado",
    ],
    "Soraia Ramos": [
        "Bai", "BKBN", "O Nosso Amor",
    ],
    "Pedro Mafama": [
        "Preço Certo",
    ],
    "Quim Barreiros": [
        "A Garagem da Vizinha", "Bacalhau à Portuguesa", "O Sorveteiro",
    ],
    "Tony Carreira": [
        "Ai Destino", "Depois de Ti Mais Nada",
    ],
    "Emanuel": [
        # Títulos confirmados na página do artista (id 381461551), cruzados
        # com os mais ouvidos no Spotify.
        "Pimba Pimba", "O Ritmo do Amor (Kuduro)", "Vamos a Elas",
        "Baby, És uma Bomba", "Rapaziada Vamos Dançar", "Dança da Paixão",
    ],
    "Ana Malhoa": [
        "Sube la Temperatura", "Tá Turbinada",
    ],
    "Marco Paulo": [
        "Eu Tenho Dois Amores", "Ninguém, Ninguém",
    ],
    "Dama": [
        "CASA", "Loucamente", "Era Eu", "Mãe", "Por ti Amor", "Ficar Óai",
    ],
    "Isak": [
        "Calipo De Cerveja", "Max Win", "Mia Fernandes", "Batota",
        "Bada Bing", "Drip Fashion", "Sergio Tacchini", "Eu Vou Ao Bairro",
        "Seguir Em Frente", "Bar Da Praia", "Telescópio", "Grab And Go",
        "Picheleiro", "Unhas Pintadas",
    ],
    "Zigarro": [
        "Calipo De Cerveja", "Max Win", "Mia Fernandes", "Batota",
        "Bada Bing", "Drip Fashion", "Sergio Tacchini", "Eu Vou Ao Bairro",
        "Seguir Em Frente", "Bar Da Praia", "Telescópio", "Grab And Go",
        "Picheleiro", "Unhas Pintadas",
    ],
    "Armando Teles": [
        "Calipo De Cerveja", "Max Win", "Mia Fernandes", "Batota",
        "Bada Bing", "Drip Fashion", "Sergio Tacchini", "Eu Vou Ao Bairro",
        "Seguir Em Frente", "Bar Da Praia", "Telescópio", "Grab And Go",
        "Picheleiro", "Unhas Pintadas",
    ],
}
