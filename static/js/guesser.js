
/* Cada número é quantos segundos se ouvem nessa tentativa. A dificuldade
   escolhe por onde se começa: em "fácil" saltam-se os arranques minúsculos,
   o que também significa menos tentativas até perder. O excerto da Deezer
   tem 30s, por isso nenhuma fase pode passar disso. */
var DIFICULDADES = {
  facil:   [1, 4, 10, 20],
  normal:  [0.5, 2, 6, 12, 22],
  dificil: [0.1, 0.5, 2, 8, 15, 30],
};
var CHAVE_PLACAR = "tugle:guesser:placar";
var CHAVE_VOLUME = "tugle:guesser:volume";
var CHAVE_DEFS = "tugle:guesser:definicoes";

function el(s){ return document.querySelector(s); }
function baseURL(){ return ""; }
function normalizar(t){
  return (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .toUpperCase().replace(/[^A-Z0-9]/g, "");
}
function segundos(n){ return String(n).replace(".", ",") + "s"; }

var defs = { dificuldade: "normal", origem: "todos", decada: "" };
var fases = DIFICULDADES.normal;
var atual = null;
var faseIndice = 0;
var tentativas = [];
var catalogo = [];
var terminado = false;
var placar = { acertos: 0, jogadas: 0, sequencia: 0 };
var paragem = null;

/* --------------------------------------------------------------- lateral */
function abrirLateral(){
  el("#cortina-lateral").classList.add("aberta");
  el("#lateral").classList.add("aberta");
}
function fecharLateral(){
  el("#cortina-lateral").classList.remove("aberta");
  el("#lateral").classList.remove("aberta");
}
el("#b-definicoes").onclick = abrirLateral;
el("#b-fechar-lateral").onclick = fecharLateral;
el("#cortina-lateral").onclick = fecharLateral;
document.addEventListener("keydown", function(ev){
  if (ev.key === "Escape") fecharLateral();
});

/* ------------------------------------------------------------------ tema */
el("#b-tema").onclick = function(){
  var escuro = document.documentElement.getAttribute("data-tema") === "escuro";
  if (escuro) document.documentElement.removeAttribute("data-tema");
  else document.documentElement.setAttribute("data-tema", "escuro");
  try { localStorage.setItem("tugle:tema", escuro ? "claro" : "escuro"); } catch(e){}
};

/* ---------------------------------------------------------------- volume */
function aplicarVolume(v){
  el("#leitor").volume = Math.max(0, Math.min(100, v)) / 100;
  el("#valor-volume").textContent = v + "%";
}
el("#f-volume").addEventListener("input", function(){
  var v = parseInt(this.value, 10);
  aplicarVolume(v);
  try { localStorage.setItem(CHAVE_VOLUME, String(v)); } catch(e){}
});

/* ------------------------------------------------------------ definições */
function guardarDefs(){
  try { localStorage.setItem(CHAVE_DEFS, JSON.stringify(defs)); } catch(e){}
}
function marcarPastilha(grupo, valor){
  var botoes = el(grupo).querySelectorAll(".pastilha");
  for (var i = 0; i < botoes.length; i++){
    botoes[i].classList.toggle("ativa", botoes[i].dataset.valor === String(valor));
  }
}
function ligarGrupo(grupo, campo, aoMudar){
  el(grupo).addEventListener("click", function(ev){
    var b = ev.target.closest(".pastilha");
    if (!b) return;
    defs[campo] = b.dataset.valor;
    marcarPastilha(grupo, defs[campo]);
    guardarDefs();
    if (aoMudar) aoMudar();
  });
}
ligarGrupo("#g-dificuldade", "dificuldade", function(){
  fases = DIFICULDADES[defs.dificuldade] || DIFICULDADES.normal;
  novaRonda();
});
ligarGrupo("#g-origem", "origem", function(){ novaRonda(); });
ligarGrupo("#g-decada", "decada", function(){ novaRonda(); });

/* ----------------------------------------------------------------- placar */
function carregarPlacar(){
  try {
    var s = localStorage.getItem(CHAVE_PLACAR);
    if (s) placar = JSON.parse(s);
  } catch(e){}
  mostrarPlacar();
}
function guardarPlacar(){
  try { localStorage.setItem(CHAVE_PLACAR, JSON.stringify(placar)); } catch(e){}
  mostrarPlacar();
}
function mostrarPlacar(){
  el("#p-acertos").textContent = placar.acertos || 0;
  el("#p-jogadas").textContent = placar.jogadas || 0;
  el("#p-sequencia").textContent = placar.sequencia || 0;
}

/* ------------------------------------------------------------------ fases */
function desenharFases(){
  var barra = el("#barra-fases");
  barra.innerHTML = "";
  var total = fases[fases.length - 1];
  var anterior = 0;
  for (var i = 0; i < fases.length; i++){
    var d = document.createElement("div");
    d.className = "segmento" + (i < faseIndice ? " gasta" : (i === faseIndice ? " ouvida" : ""));
    d.style.flex = String((fases[i] - anterior) / total);
    barra.appendChild(d);
    anterior = fases[i];
  }
  var seg = fases[Math.min(faseIndice, fases.length - 1)];
  el("#tempo-grande").textContent = segundos(seg);
  el("#marcador-texto").textContent = segundos(seg);
  el("#marcador-texto").style.left = ((seg / total) * 100) + "%";
}

/* ------------------------------------------------------------------ áudio */
/* Cada toque abre uma "geração" nova: os handlers de um toque antigo não
   fazem nada se entretanto houve outro toque ou uma paragem. */
var geracaoLeitor = 0;
function pararLeitor(){
  geracaoLeitor++;
  clearTimeout(paragem);
  var leitor = el("#leitor");
  leitor.onplaying = null; leitor.onerror = null;
  leitor.pause();
  el("#b-tocar").classList.remove("a-tocar");
}
function tocar(){
  if (!atual) return;
  var leitor = el("#leitor");
  pararLeitor();
  var g = geracaoLeitor;
  var seg = fases[Math.min(faseIndice, fases.length - 1)];
  el("#b-tocar").classList.add("a-tocar");
  function falhou(bloqueado){
    if (g !== geracaoLeitor) return;
    pararLeitor();
    mostrarDica(bloqueado
      ? "Toca outra vez no disco para ouvir."
      : "Esta música não abriu. Toca outra vez no disco para tentar de novo.");
  }
  /* o tempo da fase só começa a contar quando o som sai mesmo — numa rede
     lenta os 0,1 s não se gastam à espera do ficheiro */
  leitor.onplaying = function(){
    if (g !== geracaoLeitor) return;
    leitor.onplaying = null;
    clearTimeout(paragem);
    paragem = setTimeout(function(){ if (g === geracaoLeitor) pararLeitor(); }, seg * 1000);
  };
  leitor.onerror = function(){ falhou(false); };
  try {
    leitor.currentTime = 0;
    /* play() chamado já, dentro do toque (o iOS recusa mais tarde) */
    var p = leitor.play();
    if (p && p.catch) p.catch(function(err){
      if (err && err.name === "AbortError") return;
      falhou(err && err.name === "NotAllowedError");
    });
  } catch(e){ falhou(false); }
}
el("#b-tocar").onclick = tocar;

/* -------------------------------------------------------------- sugestões */
async function carregarCatalogo(){
  try {
    var r = await fetch(baseURL() + "/guesser/titulos");
    if (r.ok) catalogo = await r.json();
  } catch(e){ catalogo = []; }
}
var indiceSugestao = -1;
function fecharSugestoes(){
  el("#sugestoes").classList.remove("aberta");
  indiceSugestao = -1;
}
function mostrarSugestoes(){
  var texto = normalizar(el("#palpite").value);
  var caixa = el("#sugestoes");
  if (texto.length < 2 || !catalogo.length){ fecharSugestoes(); return; }

  /* Procura no título e no artista. Escrever o nome de um artista serve
     para chegar às músicas dele — a resposta continua a ser o título, por
     isso as sugestões que batem no título aparecem primeiro. */
  var porTitulo = [], porArtista = [];
  for (var i = 0; i < catalogo.length; i++){
    var e = catalogo[i];
    if (normalizar(e.titulo).indexOf(texto) !== -1) porTitulo.push(e);
    else if (normalizar(e.artista).indexOf(texto) !== -1) porArtista.push(e);
  }
  var achados = porTitulo.concat(porArtista).slice(0, 8);
  if (!achados.length){ fecharSugestoes(); return; }

  caixa.innerHTML = "";
  achados.forEach(function(e){
    var b = document.createElement("button");
    b.type = "button";
    b.appendChild(document.createTextNode(e.titulo));
    var quem = document.createElement("span");
    quem.className = "quem";
    quem.textContent = e.artista;
    b.appendChild(quem);
    b.onclick = function(){
      el("#palpite").value = e.titulo;
      fecharSugestoes();
      el("#palpite").focus();
    };
    caixa.appendChild(b);
  });
  caixa.classList.add("aberta");
}
el("#palpite").addEventListener("input", mostrarSugestoes);
el("#palpite").addEventListener("blur", function(){ setTimeout(fecharSugestoes, 150); });
el("#palpite").addEventListener("keydown", function(ev){
  var caixa = el("#sugestoes");
  var botoes = caixa.querySelectorAll("button");
  if (ev.key === "Enter"){
    if (caixa.classList.contains("aberta") && indiceSugestao >= 0 && botoes[indiceSugestao]){
      ev.preventDefault();
      botoes[indiceSugestao].click();
      return;
    }
    ev.preventDefault();
    adivinhar();
    return;
  }
  if (!caixa.classList.contains("aberta") || !botoes.length) return;
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp"){
    ev.preventDefault();
    indiceSugestao += (ev.key === "ArrowDown" ? 1 : -1);
    if (indiceSugestao < 0) indiceSugestao = botoes.length - 1;
    if (indiceSugestao >= botoes.length) indiceSugestao = 0;
    for (var i = 0; i < botoes.length; i++) botoes[i].classList.toggle("ativa", i === indiceSugestao);
  }
  if (ev.key === "Escape") fecharSugestoes();
});

/* ------------------------------------------------------------- tentativas */
function desenharTentativas(){
  var lista = el("#tentativas");
  lista.innerHTML = "";
  tentativas.forEach(function(t){
    var li = document.createElement("li");
    li.className = t.tipo === "passou" ? "passada" : "errada";
    var marca = document.createElement("span");
    marca.className = "marca";
    marca.textContent = t.tipo === "passou" ? "PASSOU" : "ERRADO";
    li.appendChild(marca);
    li.appendChild(document.createTextNode(t.texto));
    lista.appendChild(li);
  });
}

function avancarFase(){
  faseIndice++;
  if (faseIndice >= fases.length){ terminar(false); return; }
  desenharFases();
  tocar();
}

function mostrarDica(texto){
  var d = el("#dica");
  if (!texto){ d.classList.add("escondido"); d.textContent = ""; return; }
  d.textContent = texto;
  d.classList.remove("escondido");
}

/* Escrever só o nome de um artista nunca pode acertar, porque a resposta é
   o título. Em vez de gastar uma fase num palpite impossível, avisa-se. */
function ehSoArtista(texto){
  var t = normalizar(texto);
  if (!t || !catalogo.length) return false;
  var bateTitulo = false, bateArtista = false;
  for (var i = 0; i < catalogo.length; i++){
    if (normalizar(catalogo[i].titulo) === t) bateTitulo = true;
    if (normalizar(catalogo[i].artista) === t) bateArtista = true;
  }
  return bateArtista && !bateTitulo;
}

async function adivinhar(){
  if (terminado || !atual) return;
  var texto = el("#palpite").value.trim();
  if (!texto) return;
  if (ehSoArtista(texto)){
    mostrarDica("Isso é o nome de um artista — escreve o título da música. Escreve o artista para veres as músicas dele.");
    return;
  }
  mostrarDica("");
  el("#b-adivinhar").disabled = true;
  try {
    var r = await fetch(baseURL() + "/guesser/tentativa", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: atual.id, palpite: texto }),
    });
    var dados = await r.json();
    if (dados.certo){ terminar(true); return; }
    tentativas.push({ texto: texto, tipo: "errou" });
    desenharTentativas();
    el("#palpite").value = "";
    fecharSugestoes();
    avancarFase();
  } catch(e){
    /* sem rede: não gasta fase, para não penalizar por algo que não é do jogador */
  } finally {
    el("#b-adivinhar").disabled = false;
  }
}
el("#b-adivinhar").onclick = adivinhar;

el("#b-passar").onclick = function(){
  if (terminado) return;
  tentativas.push({ texto: "—", tipo: "passou" });
  desenharTentativas();
  avancarFase();
};
el("#b-desistir").onclick = function(){ if (!terminado) terminar(false); };

/* -------------------------------------------------------------------- fim */
async function terminar(acertou){
  terminado = true;
  pararLeitor();
  placar.jogadas = (placar.jogadas || 0) + 1;
  if (acertou){
    placar.acertos = (placar.acertos || 0) + 1;
    placar.sequencia = (placar.sequencia || 0) + 1;
  } else {
    placar.sequencia = 0;
  }
  guardarPlacar();

  var info = null;
  try {
    var r = await fetch(baseURL() + "/guesser/revelar/" + encodeURIComponent(atual.id));
    if (r.ok) info = await r.json();
  } catch(e){}

  var caixa = el("#resultado");
  caixa.className = "resultado " + (acertou ? "acertou" : "falhou");
  caixa.innerHTML = "";
  if (info && info.capa){
    var img = document.createElement("img");
    img.src = info.capa;
    img.alt = "";
    caixa.appendChild(img);
  }
  var texto = document.createElement("div");
  var veredito = document.createElement("div");
  veredito.className = "veredito";
  veredito.textContent = acertou
    ? "Acertaste em " + segundos(fases[Math.min(faseIndice, fases.length - 1)])
    : "Era esta";
  texto.appendChild(veredito);
  var titulo = document.createElement("div");
  titulo.className = "titulo";
  titulo.textContent = info ? info.titulo : "(não consegui ir buscar o título)";
  texto.appendChild(titulo);
  if (info){
    var artista = document.createElement("div");
    artista.className = "artista";
    artista.textContent = info.artista + (info.decada ? " · " + info.decada + "s" : "");
    texto.appendChild(artista);
  }
  caixa.appendChild(texto);

  el("#jogo").classList.add("escondido");
  el("#fim").classList.remove("escondido");
}

/* ------------------------------------------------------------------ ronda */
async function novaRonda(){
  terminado = false;
  faseIndice = 0;
  tentativas = [];
  atual = null;
  el("#fim").classList.add("escondido");
  el("#jogo").classList.add("escondido");
  el("#carregando").classList.remove("escondido");
  el("#carregando").textContent = "A escolher uma música…";
  el("#palpite").value = "";
  fecharSugestoes();
  mostrarDica("");
  desenharTentativas();

  var url = baseURL() + "/guesser/nova?origem=" + encodeURIComponent(defs.origem)
    + "&dificuldade=" + encodeURIComponent(defs.dificuldade)
    + (defs.decada ? "&decada=" + encodeURIComponent(defs.decada) : "");
  try {
    var r = await fetch(url);
    if (!r.ok){
      var erro = await r.json().catch(function(){ return {}; });
      el("#carregando").textContent = erro.detail || "Não consegui escolher uma música com este filtro.";
      return;
    }
    atual = await r.json();
  } catch(e){
    el("#carregando").textContent = "Não consegui ligar ao servidor. Tenta outra vez.";
    return;
  }

  el("#leitor").src = atual.audio;
  el("#carregando").classList.add("escondido");
  el("#jogo").classList.remove("escondido");
  desenharFases();
}
el("#b-outra").onclick = novaRonda;

/* --------------------------------------------------------------- arranque */
(async function(){
  carregarPlacar();

  var v = 80;
  try {
    var s = localStorage.getItem(CHAVE_VOLUME);
    if (s !== null && !isNaN(parseInt(s, 10))) v = parseInt(s, 10);
  } catch(e){}
  el("#f-volume").value = v;
  aplicarVolume(v);

  try {
    var g = localStorage.getItem(CHAVE_DEFS);
    if (g) defs = Object.assign(defs, JSON.parse(g));
  } catch(e){}
  fases = DIFICULDADES[defs.dificuldade] || DIFICULDADES.normal;
  marcarPastilha("#g-dificuldade", defs.dificuldade);
  marcarPastilha("#g-origem", defs.origem);

  try {
    var r = await fetch(baseURL() + "/opcoes-modo?desde=1900&min_faixas=5");
    if (r.ok){
      var opcoes = await r.json();
      var caixa = el("#g-decada");
      (opcoes.decadas || []).forEach(function(d){
        var b = document.createElement("button");
        b.className = "pastilha";
        b.dataset.valor = d;
        b.textContent = d + "s";
        caixa.appendChild(b);
      });
      // a década guardada só pode ser marcada depois das pastilhas existirem
      marcarPastilha("#g-decada", defs.decada);
    }
  } catch(e){}

  carregarCatalogo();
  await novaRonda();
})();
