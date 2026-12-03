

function el(s){ return document.querySelector(s); }
function normalizar(t){
  return (t||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toUpperCase().replace(/[^A-Z0-9]/g,"");
}
function criar(tag,cls,txt){ var e=document.createElement(tag); if(cls)e.className=cls; if(txt!=null)e.textContent=txt; return e; }
/* Escapa um valor para o pôr dentro de HTML. Os nomes vêm do chat da
   Twitch (qualquer pessoa escreve lá) — nunca podem entrar crus no innerHTML. */
function esc(v){
  return String(v == null ? "" : v).replace(/[&<>"']/g, function(c){
    return { "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" }[c];
  });
}

if (!CLIENT_ID || CLIENT_ID.indexOf("COLOCA_AQUI") === 0){
  el("#aviso-sem-client-id").style.display = "block";
  el("#b-login-twitch").disabled = true;
}

/* ============ puzzle de hoje ============ */
var entradas = [], indiceAtual = -1, respondida = false;

/* ============ pistas que vão aparecendo + rondas automáticas ============
   Durante a ronda, letras da resposta vão sendo reveladas aos poucos
   (_ N _ M _ _ R _). Acertar antes de aparecerem letras vale mais pontos.
   Em modo automático a música toca sozinha, a resposta é revelada no fim
   do tempo e a palavra seguinte começa sem cliques. */
var PONTOS_MAX = 3;
var PAUSA_ENTRE_RONDAS = 6;        // segundos a mostrar a resposta antes da seguinte
var INTERVALO_SEM_LIMITE = 8;      // sem temporizador: uma letra nova a cada 8 s
var reveladas = {}, ordemRevelar = [], maxRevelar = 0;
var revelarIds = [], proximaId = null, proximaContagemId = null;

function rondasAutomaticas(){ return el("#stream-rondas").value === "auto"; }

function posicoesDeLetras(resposta){
  var pos = [];
  for (var i = 0; i < resposta.length; i++) if (normalizar(resposta[i])) pos.push(i);
  return pos;
}
function pontosAgora(){
  var n = Object.keys(reveladas).length;
  if (n === 0) return PONTOS_MAX;
  if (n <= Math.ceil(maxRevelar / 2)) return PONTOS_MAX - 1;
  return 1;
}
function desenharLetras(mostrarTudo){
  var e = entradaAtual(), caixa = el("#letras-pista");
  if (!e){ caixa.innerHTML = ""; return; }
  caixa.innerHTML = "";
  for (var i = 0; i < e.resposta.length; i++){
    var ch = e.resposta[i];
    if (ch === " "){ caixa.appendChild(criar("span", "espaco")); continue; }
    if (!normalizar(ch)){ caixa.appendChild(criar("span", "sinal", ch)); continue; }
    var visivel = mostrarTudo || reveladas[i];
    caixa.appendChild(criar("span", "letra" + (visivel ? " vista" : ""), visivel ? ch.toUpperCase() : ""));
  }
  var letras = normalizar(e.resposta).length;
  el("#meta-pista").textContent = mostrarTudo
    ? letras + " letras"
    : letras + " letras · vale " + pontosAgora() + " ponto" + (pontosAgora() === 1 ? "" : "s");
}
function revelarLetra(){
  if (respondida || !ordemRevelar.length || Object.keys(reveladas).length >= maxRevelar) return;
  reveladas[ordemRevelar.shift()] = true;
  desenharLetras(false);
  tocarBip(660, 90);
}
function pararPistas(){
  revelarIds.forEach(clearTimeout); revelarIds = [];
}
function prepararPistas(){
  pararPistas();
  var e = entradaAtual();
  reveladas = {};
  var pos = posicoesDeLetras(e.resposta);
  // revela no máximo 60% das letras: a última parte fica sempre para o chat
  maxRevelar = pos.length <= 2 ? 0 : Math.floor(pos.length * 0.6);
  ordemRevelar = pos.slice();
  for (var i = ordemRevelar.length - 1; i > 0; i--){
    var j = Math.floor(Math.random() * (i + 1));
    var t = ordemRevelar[i]; ordemRevelar[i] = ordemRevelar[j]; ordemRevelar[j] = t;
  }
  var segundos = parseInt(el("#stream-temporizador").value, 10) || 0;
  for (var k = 0; k < maxRevelar; k++){
    // com temporizador: espalhadas entre 30% e 90% do tempo; sem: uma a cada 8 s
    var quando = segundos
      ? segundos * (0.3 + 0.6 * (maxRevelar === 1 ? 0.5 : k / (maxRevelar - 1)))
      : INTERVALO_SEM_LIMITE * (k + 1);
    revelarIds.push(setTimeout(revelarLetra, quando * 1000));
  }
  desenharLetras(false);
}
function cancelarProxima(){
  clearTimeout(proximaId); clearInterval(proximaContagemId);
  proximaId = proximaContagemId = null;
  var c = el("#contagem-proxima"); if (c) c.remove();
}
function fimDeRonda(){
  pararPistas();
  desenharLetras(true);
  if (!rondasAutomaticas()) return;
  var ultima = indiceAtual >= entradas.length - 1;
  if (ultima) return;
  var restam = PAUSA_ENTRE_RONDAS;
  var aviso = criar("div", "contagem-proxima", "Próxima em " + restam + "…");
  aviso.id = "contagem-proxima";
  el("#zona-resposta").appendChild(aviso);
  proximaContagemId = setInterval(function(){
    restam--;
    if (restam > 0) aviso.textContent = "Próxima em " + restam + "…";
  }, 1000);
  proximaId = setTimeout(proximaPalavra, PAUSA_ENTRE_RONDAS * 1000);
}
var placar = {};

var modoStream = { origem: "todos", decada: "todas" };

async function novoJogo(){
  el("#progresso").textContent = "A montar um jogo novo…";
  el("#temporizador-visual").textContent = "";
  try {
    var quantidade = parseInt(el("#stream-quantidade").value, 10) || 20;
    var params = new URLSearchParams({ origem: modoStream.origem, quantidade: quantidade });
    if (modoStream.decada && modoStream.decada !== "todas") params.set("decada", modoStream.decada);
    var controlador = new AbortController();
    var tempoLimite = setTimeout(function(){ controlador.abort(); }, 15000);
    var r;
    try {
      r = await fetch("/puzzle/stream?" + params.toString(), { signal: controlador.signal });
    } finally {
      clearTimeout(tempoLimite);
    }
    if (!r.ok){
      var erro = await r.json().catch(function(){ return {}; });
      throw new Error(erro.detail || ("estado " + r.status));
    }
    var p = await r.json();
    var partesNome = [];
    if (modoStream.origem !== "todos") partesNome.push(modoStream.origem === "nacional" ? "Nacional" : "Internacional");
    if (modoStream.decada && modoStream.decada !== "todas") partesNome.push("anos " + modoStream.decada);
    el("#etiqueta-dia").textContent = partesNome.length ? partesNome.join(", ") : "Jogo novo";
    entradas = p.entradas.slice();
    for (var i = entradas.length - 1; i > 0; i--){
      var j = Math.floor(Math.random() * (i + 1));
      var tmp = entradas[i]; entradas[i] = entradas[j]; entradas[j] = tmp;
    }
    indiceAtual = -1;
    proximaPalavra();
  } catch(e){
    var msg = e && e.name === "AbortError"
      ? "O servidor demorou demasiado tempo a responder. Tenta outra vez."
      : (e.message || "Não consegui montar um jogo novo.");
    el("#progresso").textContent = msg;
  }
}

async function carregarDecadasStream(){
  try {
    var r = await fetch("/opcoes-modo");
    if (!r.ok) return;
    var d = await r.json();
    var grupo = el("#stream-decada");
    var temasConhecidos = { "1990":"tema-1990", "2000":"tema-2000", "2010":"tema-2010", "2020":"tema-2020" };
    (d.decadas || []).forEach(function(dec){
      var tema = temasConhecidos[String(dec)] || "tema-outro";
      var b = criar("button", "cartao-decada-cfg " + tema);
      var span = criar("span", null, "'" + String(dec).slice(-2));
      b.appendChild(span);
      b.dataset.valor = dec;
      grupo.appendChild(b);
    });
  } catch(e){}
}
function ligarSegmentadoStream(id, chave){
  el(id).addEventListener("click", function(ev){
    var b = ev.target.closest("[data-valor]");
    if (!b) return;
    el(id).querySelectorAll("[data-valor]").forEach(function(x){ x.classList.remove("ativo"); });
    b.classList.add("ativo");
    modoStream[chave] = b.dataset.valor;
  });
}
ligarSegmentadoStream("#stream-origem", "origem");
ligarSegmentadoStream("#stream-decada", "decada");

/* ============ contagem decrescente antes de começar ============ */
var contextoAudio = null;
function tocarBip(frequencia, duracaoMs){
  try {
    if (!contextoAudio) contextoAudio = new (window.AudioContext || window.webkitAudioContext)();
    var osc = contextoAudio.createOscillator();
    var ganho = contextoAudio.createGain();
    osc.type = "sine";
    osc.frequency.value = frequencia;
    ganho.gain.setValueAtTime(0.18, contextoAudio.currentTime);
    ganho.gain.exponentialRampToValueAtTime(0.001, contextoAudio.currentTime + duracaoMs / 1000);
    osc.connect(ganho); ganho.connect(contextoAudio.destination);
    osc.start();
    osc.stop(contextoAudio.currentTime + duracaoMs / 1000);
  } catch(e){}
}

function correrCountdown(callback){
  var numeros = [3, 2, 1];
  el("#tela-countdown").style.display = "flex";
  function passo(i){
    if (i >= numeros.length){
      tocarBip(880, 350); // bip final, mais agudo, a marcar o arranque
      el("#tela-countdown").style.display = "none";
      callback();
      return;
    }
    var el2 = el("#numero-countdown");
    el2.textContent = numeros[i];
    el2.style.animation = "none";
    void el2.offsetWidth;
    el2.style.animation = "";
    tocarBip(520, 180);
    setTimeout(function(){ passo(i + 1); }, 800);
  }
  passo(0);
}

el("#b-comecar-jogo").onclick = function(){
  el("#tela-configuracao").style.display = "none";
  correrCountdown(function(){
    el("#zona-jogo").style.display = "";
    el("#b-reconfigurar").style.display = "inline-block";
    novoJogo();
  });
};
el("#b-reconfigurar").onclick = function(){
  pararTemporizador();
  pararSom();
  pararPistas();
  cancelarProxima();
  el("#zona-jogo").style.display = "none";
  el("#b-reconfigurar").style.display = "none";
  el("#etiqueta-dia").textContent = "";
  el("#tela-configuracao").style.display = "";
};

function entradaAtual(){ return entradas[indiceAtual]; }

var temporizadorId = null;
function pararTemporizador(){
  if (temporizadorId){ clearInterval(temporizadorId); temporizadorId = null; }
  var elTemp = el("#temporizador-visual");
  if (elTemp) elTemp.textContent = "";
}
function arrancarTemporizador(){
  var segundos = parseInt(el("#stream-temporizador").value, 10) || 0;
  if (!segundos) return; // "Sem limite"
  var restam = segundos;
  var elTemp = el("#temporizador-visual");
  if (elTemp) elTemp.textContent = " · ⏱ " + restam + "s";
  temporizadorId = setInterval(function(){
    restam--;
    if (restam <= 0){
      pararTemporizador();
      if (!respondida) el("#b-revelar").click();
      return;
    }
    var e2 = el("#temporizador-visual");
    if (e2) e2.textContent = " · ⏱ " + restam + "s";
  }, 1000);
}

function proximaPalavra(){
  cancelarProxima();
  pararPistas();
  indiceAtual++;
  respondida = false;
  el("#zona-resposta").innerHTML = "";
  el("#b-proxima").style.display = "none";
  el("#b-saltar").disabled = false;
  el("#b-revelar").disabled = false;
  pararSom();
  pararTemporizador();

  if (indiceAtual >= entradas.length){
    el("#progresso").textContent = "Puzzle de hoje esgotado — recarrega a página para outra ronda.";
    el("#pista").textContent = "Já passámos por todas as palavras de hoje.";
    el("#meta-pista").textContent = "";
    el("#letras-pista").innerHTML = "";
    return;
  }
  var e = entradaAtual();
  el("#progresso").textContent = "Palavra " + (indiceAtual+1) + " de " + entradas.length;
  el("#pista").textContent = e.pista;
  prepararPistas();
  arrancarTemporizador();
  if (rondasAutomaticas()){
    setTimeout(function(){ if (entradaAtual() === e && !respondida) tocarExcerto(); }, 700);
    enviarMensagemChat("🎵 Palavra " + (indiceAtual+1) + "/" + entradas.length + ": " + e.pista + " (" + normalizar(e.resposta).length + " letras)");
  }
}

function pararSom(){
  var som = el("#som");
  som.pause(); som.currentTime = 0;
  el("#disco").classList.remove("girar");
  el("#disco-icone").textContent = "▶";
}

function tocarExcerto(){
  var e = entradaAtual();
  if (!e) return;
  var som = el("#som");
  som.src = e.audio;
  som.onloadedmetadata = function(){
    som.currentTime = e.inicio || 6;
    som.play();
    el("#disco").classList.add("girar");
    el("#disco-icone").textContent = "\u275a\u275a";
    setTimeout(function(){ if (!som.paused) pararSom(); }, (e.dur || 8) * 1000);
  };
  som.load();
}
el("#disco").onclick = function(){
  if (!entradaAtual()) return;
  if (!el("#som").paused){ pararSom(); return; }
  tocarExcerto();
};
el("#som").onended = pararSom;

// localStorage pode estar bloqueado (modo privado, cookies desligados)
var volumeGuardado = NaN;
try { volumeGuardado = parseFloat(localStorage.getItem("tugle_stream_volume")); } catch(e){}
if (!isNaN(volumeGuardado)){
  el("#volume").value = volumeGuardado;
  el("#som").volume = volumeGuardado;
} else {
  el("#som").volume = el("#volume").value;
}
el("#volume").addEventListener("input", function(){
  el("#som").volume = this.value;
  try { localStorage.setItem("tugle_stream_volume", this.value); } catch(e){}
});

function acertou(utilizador){
  if (respondida || indiceAtual >= entradas.length) return;
  respondida = true;
  pararTemporizador();
  var e = entradaAtual();
  var ganhos = pontosAgora();
  pararSom();
  placar[utilizador] = (placar[utilizador] || 0) + ganhos;
  desenharPlacar();
  var caixa = criar("div", "resposta-revelada certa", "\ud83c\udf89 " + utilizador + " acertou \u2014 " + e.resposta + " (+" + ganhos + ")");
  el("#zona-resposta").innerHTML = "";
  el("#zona-resposta").appendChild(caixa);
  el("#b-saltar").disabled = true;
  el("#b-revelar").disabled = true;
  el("#b-proxima").style.display = "inline-block";

  enviarMensagemChat("\ud83c\udf89 " + utilizador + " acertou (+" + ganhos + ")! A resposta era: " + e.resposta);
  fimDeRonda();
}

el("#b-saltar").onclick = function(){
  if (respondida || indiceAtual >= entradas.length) return;
  respondida = true;
  pararTemporizador();
  pararSom();
  el("#zona-resposta").innerHTML = '<div class="resposta-revelada saltada">Saltada \u2014 ' + esc(entradaAtual().resposta) + '</div>';
  el("#b-saltar").disabled = true;
  el("#b-revelar").disabled = true;
  el("#b-proxima").style.display = "inline-block";
  fimDeRonda();
};
el("#b-revelar").onclick = function(){
  if (respondida || indiceAtual >= entradas.length) return;
  respondida = true;
  pararTemporizador();
  var e = entradaAtual();
  pararSom();
  el("#zona-resposta").innerHTML = '<div class="resposta-revelada saltada">Resposta: ' + esc(e.resposta) + '</div>';
  el("#b-saltar").disabled = true;
  el("#b-revelar").disabled = true;
  el("#b-proxima").style.display = "inline-block";
  enviarMensagemChat("A resposta era: " + e.resposta + ". Próxima!");
  fimDeRonda();
};
el("#b-proxima").onclick = proximaPalavra;

function desenharPlacar(){
  var lista = el("#lista-placar");
  var nomes = Object.keys(placar).sort(function(a,b){ return placar[b]-placar[a]; });
  lista.innerHTML = "";
  el("#placar-vazio").style.display = nomes.length ? "none" : "block";
  nomes.forEach(function(nome, i){
    var li = criar("li");
    li.appendChild(criar("span","pos", (i+1)+"."));
    li.appendChild(criar("span","nome", nome));
    li.appendChild(criar("span","pontos", placar[nome]));
    lista.appendChild(li);
  });
}
el("#b-reiniciar-placar").onclick = function(){
  el("#cortina-confirmar-placar").classList.add("aberta");
  el("#modal-confirmar-placar").classList.add("aberta");
};
function fecharConfirmarPlacar(){
  el("#cortina-confirmar-placar").classList.remove("aberta");
  el("#modal-confirmar-placar").classList.remove("aberta");
}
el("#b-cancelar-reiniciar").onclick = fecharConfirmarPlacar;
el("#cortina-confirmar-placar").onclick = fecharConfirmarPlacar;
el("#b-confirmar-reiniciar").onclick = function(){
  placar = {};
  desenharPlacar();
  fecharConfirmarPlacar();
};

/* ============ login com a Twitch (OAuth, para poder escrever no chat) ============ */
function urlLoginTwitch(){
  var redirect = encodeURIComponent(location.origin + location.pathname);
  var scope = encodeURIComponent("chat:read chat:edit");
  return "https://id.twitch.tv/oauth2/authorize?client_id=" + CLIENT_ID +
    "&redirect_uri=" + redirect + "&response_type=token&scope=" + scope;
}
function lerTokenGuardado(){
  var hash = location.hash.startsWith("#") ? location.hash.slice(1) : location.hash;
  var params = new URLSearchParams(hash);
  var token = params.get("access_token");
  if (token){
    sessionStorage.setItem("tugle_twitch_token", token);
    history.replaceState(null, "", location.pathname + location.search);
  }
  return token || sessionStorage.getItem("tugle_twitch_token");
}
async function obterUtilizadorTwitch(token){
  try {
    var r = await fetch("https://api.twitch.tv/helix/users", {
      headers: { "Authorization": "Bearer " + token, "Client-Id": CLIENT_ID }
    });
    if (!r.ok) return null;
    var d = await r.json();
    return (d.data && d.data[0]) ? d.data[0].login : null;
  } catch(e){ return null; }
}

var tokenTwitch = null, utilizadorTwitch = null;

async function verificarLoginExistente(){
  var token = lerTokenGuardado();
  if (!token) return;
  var utilizador = await obterUtilizadorTwitch(token);
  if (!utilizador){
    sessionStorage.removeItem("tugle_twitch_token");
    return;
  }
  tokenTwitch = token; utilizadorTwitch = utilizador;
  mostrarSessaoLigada();
}
function mostrarSessaoLigada(){
  el("#b-login-twitch").style.display = "none";
  el("#quem-esta-ligado").style.display = "inline";
  el("#quem-esta-ligado").innerHTML = "Ligado como <b>" + esc(utilizadorTwitch) + "</b>";
  el("#b-logout").style.display = "inline-block";
  if (!el("#canal").value) el("#canal").value = utilizadorTwitch;
}
el("#b-login-twitch").onclick = function(){ location.href = urlLoginTwitch(); };
el("#b-logout").onclick = function(){
  sessionStorage.removeItem("tugle_twitch_token");
  tokenTwitch = null; utilizadorTwitch = null;
  el("#b-login-twitch").style.display = "inline-block";
  el("#quem-esta-ligado").style.display = "none";
  el("#b-logout").style.display = "none";
};

/* ============ chat da Twitch (leitura sempre; escrita só com login) ============ */
var ws = null, canalLigado = "";

function ligarTwitch(canal){
  canal = canal.trim().toLowerCase().replace(/^#/, "");
  if (!canal) return;
  if (ws){ try { ws.close(); } catch(e){} }
  canalLigado = canal;

  el("#estado-ligacao").textContent = "A ligar\u2026";
  el("#estado-ligacao").className = "estado-ligacao off";

  ws = new WebSocket("wss://irc-ws.chat.twitch.tv:443");
  ws.onopen = function(){
    if (tokenTwitch && utilizadorTwitch){
      ws.send("CAP REQ :twitch.tv/commands");
      ws.send("PASS oauth:" + tokenTwitch);
      ws.send("NICK " + utilizadorTwitch);
    } else {
      ws.send("PASS SCHMOOPIIE");
      ws.send("NICK justinfan" + Math.floor(10000 + Math.random()*89999));
    }
    ws.send("JOIN #" + canal);
  };
  ws.onmessage = function(ev){
    String(ev.data).split("\r\n").forEach(processarLinhaIRC);
  };
  ws.onclose = function(){
    el("#estado-ligacao").textContent = "Desligado";
    el("#estado-ligacao").className = "estado-ligacao off";
  };
  ws.onerror = function(){
    el("#estado-ligacao").textContent = "Erro na liga\u00e7\u00e3o";
    el("#estado-ligacao").className = "estado-ligacao off";
  };

  el("#canal-atual").innerHTML = "Canal: <b>#" + esc(canal) + "</b>" +
    (tokenTwitch ? " · a escrever como " + esc(utilizadorTwitch) : " · só a ler (sem login)");
}

function enviarMensagemChat(texto){
  if (!ws || ws.readyState !== WebSocket.OPEN || !tokenTwitch || !canalLigado) return;
  ws.send("PRIVMSG #" + canalLigado + " :" + texto);
}

function processarLinhaIRC(linha){
  if (!linha) return;
  if (linha.indexOf("PING") === 0){
    ws.send("PONG :tmi.twitch.tv");
    return;
  }
  if (linha.indexOf("JOIN #") > -1 && (linha.indexOf("justinfan") > -1 || (utilizadorTwitch && linha.indexOf(":"+utilizadorTwitch) === 0))){
    el("#estado-ligacao").textContent = "Ligado";
    el("#estado-ligacao").className = "estado-ligacao on";
    return;
  }
  if (linha.indexOf("NOTICE") > -1 && linha.toLowerCase().indexOf("login authentication failed") > -1){
    el("#estado-ligacao").textContent = "Falha no login — token expirado?";
    el("#estado-ligacao").className = "estado-ligacao off";
    return;
  }
  var m = linha.match(/^:([a-zA-Z0-9_]+)!\S+ PRIVMSG #\S+ :(.*)$/);
  if (!m) return;
  var utilizador = m[1], mensagem = m[2];
  processarMensagemChat(utilizador, mensagem);
}

function processarMensagemChat(utilizador, mensagem){
  if (respondida || indiceAtual >= entradas.length || indiceAtual < 0) return;
  var e = entradaAtual();
  if (!e) return;
  if (normalizar(mensagem) === normalizar(e.resposta)){
    acertou(utilizador);
  }
}

el("#b-ligar").onclick = function(){ ligarTwitch(el("#canal").value); };
el("#canal").addEventListener("keydown", function(ev){ if (ev.key === "Enter") el("#b-ligar").click(); });

carregarDecadasStream();
verificarLoginExistente();
