
(function(){
"use strict";

setTimeout(function(){
  var e = document.getElementById("ecra-reload");
  if (e && e.style.display !== "none"){ e.classList.add("escondido"); e.style.display = "none"; }
}, 8000);

/* ============ armazenamento ============ */
/* Se alojares isto tu próprio, troca estas duas funções por localStorage. */
var memoria = {};
var loja = {
  get: async function(k){
    if (window.storage){ try{ var r = await window.storage.get(k); if (r) return r.value; }catch(e){} }
    try { return localStorage.getItem(k); } catch(e){ return memoria[k] || null; }
  },
  set: async function(k,v){
    if (window.storage){ try{ await window.storage.set(k,v); }catch(e){} }
    try { localStorage.setItem(k, v); } catch(e){ memoria[k] = v; }
  },
  remove: async function(k){
    if (window.storage){ try{ await window.storage.delete(k); }catch(e){} }
    try { localStorage.removeItem(k); } catch(e){ delete memoria[k]; }
  }
};
var CHAVE = "tugle:puzzles", CHAVE_CFG = "tugle:config";

/* ============ utilitários ============ */
function normalizar(t){
  return (t||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toUpperCase().replace(/[^A-Z0-9]/g,"");
}
function id(){ return Math.random().toString(36).slice(2,9); }
function el(q){ return document.querySelector(q); }
function criar(tag,cls,txt){ var e=document.createElement(tag); if(cls)e.className=cls; if(txt!=null)e.textContent=txt; return e; }
function limparTitulo(t){
  return (t||"").replace(/\s*[\(\[][^\)\]]*(remaster|remix|ao vivo|live|version|edit|feat)[^\)\]]*[\)\]]/ig,"")
                .replace(/\s*-\s*(remaster|ao vivo|live).*$/i,"").trim();
}

/* ============ APIs de música ============ */
var config = { backend:"" };

function baseURL(){
  // Vazio = a mesma morada que serviu esta página. É o caso normal em produção:
  // o backend serve o tugle.html, por isso "/puzzle/hoje" já aponta para si próprio.
  // Só precisa de ser preenchido no editor se quiseres apontar para OUTRO servidor.
  return config.backend ? config.backend.replace(/\/+$/,"") : "";
}

/* ============ gerador de grelha ============ */
function gerarGrelha(entradas){
  var itens = entradas.map(function(e){ return { entradaId:e.id, palavra:normalizar(e.resposta) }; })
    .filter(function(i){ return i.palavra.length >= 2; })
    .sort(function(a,b){ return b.palavra.length - a.palavra.length; });
  if (!itens.length) return { erro:"Não há respostas com pelo menos duas letras." };

  var mapa = {}, colocadas = [], falhadas = [];
  function chave(r,c){ return r+","+c; }
  function testar(p,r,c,dir){
    for (var j=0;j<colocadas.length;j++){
      if (colocadas[j].r===r && colocadas[j].c===c && colocadas[j].dir===dir) return null;
    }
    var dr = dir==="down"?1:0, dc = dir==="across"?1:0;
    if (mapa[chave(r-dr,c-dc)]) return null;
    if (mapa[chave(r+dr*p.length, c+dc*p.length)]) return null;
    var cruz = 0;
    for (var i=0;i<p.length;i++){
      var rr=r+dr*i, cc=c+dc*i, ex=mapa[chave(rr,cc)];
      if (ex){ if (ex!==p[i]) return null; cruz++; }
      else {
        var pr = dir==="across"?1:0, pc = dir==="across"?0:1;
        if (mapa[chave(rr-pr,cc-pc)] || mapa[chave(rr+pr,cc+pc)]) return null;
      }
    }
    return cruz;
  }
  function assentar(item,r,c,dir){
    var dr = dir==="down"?1:0, dc = dir==="across"?1:0;
    for (var i=0;i<item.palavra.length;i++) mapa[chave(r+dr*i,c+dc*i)] = item.palavra[i];
    colocadas.push({ entradaId:item.entradaId, palavra:item.palavra, r:r, c:c, dir:dir });
  }
  assentar(itens[0],0,0,"across");

  function centro(){
    if (!colocadas.length) return { r:0, c:0 };
    var sr=0, sc=0;
    colocadas.forEach(function(p){ sr+=p.r; sc+=p.c; });
    return { r: sr/colocadas.length, c: sc/colocadas.length };
  }

  function melhorEncaixe(item){
    var melhor = null, ctr = centro();
    for (var p=0;p<colocadas.length;p++){
      var base = colocadas[p], novaDir = base.dir==="across"?"down":"across";
      for (var bi=0;bi<base.palavra.length;bi++){
        for (var wi=0;wi<item.palavra.length;wi++){
          if (base.palavra[bi] !== item.palavra[wi]) continue;
          var br = base.r + (base.dir==="down"?bi:0), bc = base.c + (base.dir==="across"?bi:0);
          var r = br - (novaDir==="down"?wi:0), c = bc - (novaDir==="across"?wi:0);
          var cruz = testar(item.palavra,r,c,novaDir);
          if (!cruz) continue;
          var nota = cruz*100 - (Math.abs(r-ctr.r) + Math.abs(c-ctr.c));
          if (!melhor || nota > melhor.nota) melhor = { r:r,c:c,dir:novaDir,nota:nota };
        }
      }
    }
    return melhor;
  }

  // Várias passagens: uma palavra que não encaixou logo pode encaixar depois
  // de outras já estarem colocadas — não desistir à primeira tentativa.
  var pendentes = itens.slice(1), progresso = true;
  while (progresso && pendentes.length){
    progresso = false;
    var restantes = [];
    pendentes.forEach(function(item){
      var melhor = melhorEncaixe(item);
      if (melhor){ assentar(item,melhor.r,melhor.c,melhor.dir); progresso = true; }
      else restantes.push(item);
    });
    pendentes = restantes;
  }
  falhadas = pendentes.map(function(p){ return p.palavra; });
  var rs=[], cs=[];
  Object.keys(mapa).forEach(function(k){ var p=k.split(","); rs.push(+p[0]); cs.push(+p[1]); });
  var minR=Math.min.apply(null,rs), minC=Math.min.apply(null,cs);
  var linhas=Math.max.apply(null,rs)-minR+1, colunas=Math.max.apply(null,cs)-minC+1;
  colocadas.forEach(function(p){ p.r-=minR; p.c-=minC; });
  colocadas.sort(function(a,b){ return (a.r-b.r)||(a.c-b.c); });
  var nums={}, prox=1;
  colocadas.forEach(function(p){ var k=p.r+","+p.c; if(!nums[k]) nums[k]=prox++; p.num=nums[k]; });
  return { linhas:linhas, colunas:colunas, colocadas:colocadas, falhadas:falhadas };
}

/* ============ estado de jogo ============ */
var puzzles = [], atual = null;
var celulas = {}, resposta = {}, sel = null, dir = "across";
var resolvido = {};   // entradaId -> true
var infos = {};       // entradaId -> { palavra, titulo, artista, capa } (só depois de acertar)
var pendentes = {};   // entradaId -> true enquanto o servidor confirma a palavra
/* Os puzzles do servidor não trazem as respostas: cada palavra é
   confirmada em /puzzle/{id}/verificar. Os puzzles locais (editor, links
   #p=) continuam a trazer a palavra na grelha e verificam-se aqui. */
function modoServidor(){ return !!(atual && atual.verificacao === "servidor"); }
function tam(w){ return w.palavra ? w.palavra.length : (w.len || 0); }
function urlPuzzle(sufixo){ return baseURL() + "/puzzle/" + encodeURIComponent(atual.id) + sufixo; }
async function pedirAoServidor(sufixo, corpo){
  var r = await fetch(urlPuzzle(sufixo), {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo)
  });
  if (!r.ok) throw new Error("HTTP " + r.status);
  return r.json();
}
window.tugleDebug = function(){
  return { resolvido: Object.assign({}, resolvido), resposta: Object.assign({}, resposta),
    totalEntradas: atual ? atual.grelha.colocadas.length : 0 };
};
var erroTemporario = {}; // "r,c" -> true, para o flash vermelho
var ajudaUsada = false;
var ajudaPorPalavra = {}; // entradaId -> true, se essa palavra levou ajuda
var LIMITE_CHECKS = 3;
var checksUsados = 0; // quantas ajudas (letra/palavra/puzzle) já foram gastas neste puzzle

function chaveProgresso(id){ return "tugle:progresso:" + id; }
async function guardarProgresso(){
  if (!atual) return;
  try {
    await loja.set(chaveProgresso(atual.id), JSON.stringify({
      resposta: resposta, resolvido: resolvido, infos: infos,
      ajudaUsada: ajudaUsada, ajudaPorPalavra: ajudaPorPalavra, checksUsados: checksUsados,
      atualizado_em: new Date().toISOString()
    }));
  } catch(e){}
  sincronizarProgressoConta();
}
var temporizadorSincProgresso = null;
function sincronizarProgressoConta(){
  if (!contaAtual || !atual) return;
  var puzzleId = atual.id;
  clearTimeout(temporizadorSincProgresso);
  temporizadorSincProgresso = setTimeout(async function(){
    var token = await loja.get(CHAVE_CONTA_TOKEN);
    if (!token) return;
    var total = atual.grelha.colocadas.length;
    var feitas = Object.keys(resolvido).length;
    var concluido = total > 0 && feitas >= total;
    try {
      await fetch(baseURL() + "/conta/progresso/" + encodeURIComponent(puzzleId), {
        method: "PUT",
        headers: { "Content-Type": "application/json", "Authorization": "Bearer " + token },
        body: JSON.stringify({
          conteudo: { resposta: resposta, resolvido: resolvido, infos: infos, ajudaUsada: ajudaUsada, ajudaPorPalavra: ajudaPorPalavra, checksUsados: checksUsados },
          concluido: concluido,
          sem_ajuda: concluido ? !ajudaUsada : null,
        }),
      });
    } catch(e){ /* falha silenciosa — o localStorage já ficou bem guardado */ }
  }, 1500); // espera a pessoa parar de escrever antes de mandar ao servidor
}
/* Compara duas versões do mesmo puzzle. Não uso só o relógio porque o do
   dispositivo e o do servidor podem estar dessincronizados, e um relógio
   adiantado fazia ganhar sempre a versão errada. Num puzzle de palavras
   cruzadas o progresso é quase sempre cumulativo — quem tem mais palavras
   resolvidas e mais letras escritas esteve lá mais tempo. O tempo serve
   só para desempatar. */
function pontuarProgresso(p){
  if (!p) return [-1, -1];
  var resolvidas = p.resolvido ? Object.keys(p.resolvido).length : 0;
  var letras = 0, r = p.resposta || {};
  for (var k in r) if (r[k]) letras++;
  return [resolvidas, letras];
}
function progressoDoServidorGanha(local, servidor, quandoServidor){
  var a = pontuarProgresso(local), b = pontuarProgresso(servidor);
  if (b[0] !== a[0]) return b[0] > a[0];
  if (b[1] !== a[1]) return b[1] > a[1];
  // empate: fica com o mais recente, se ambos tiverem data
  var tLocal = Date.parse(local && local.atualizado_em || "");
  var tServidor = Date.parse(quandoServidor || "");
  if (isNaN(tLocal) || isNaN(tServidor)) return false;
  return tServidor > tLocal;
}
async function puxarProgressoDaConta(){
  if (!contaAtual) return;
  var token = await loja.get(CHAVE_CONTA_TOKEN);
  if (!token) return;
  try {
    var r = await fetch(baseURL() + "/conta/progresso", { headers: { "Authorization": "Bearer " + token } });
    if (!r.ok) return;
    var registos = await r.json();
    var concluidos = await concluidosGuardados();
    var mudouConcluidos = false;
    for (var i=0;i<registos.length;i++){
      var reg = registos[i];
      var chaveLocal = chaveProgresso(reg.puzzle_id);
      var bruto = await loja.get(chaveLocal);
      var local = null;
      if (bruto){ try { local = JSON.parse(bruto); } catch(e){ local = null; } }
      if (!local || progressoDoServidorGanha(local, reg.conteudo, reg.atualizado_em)){
        var vindo = reg.conteudo || {};
        vindo.atualizado_em = reg.atualizado_em || new Date().toISOString();
        await loja.set(chaveLocal, JSON.stringify(vindo));
      }
      if (reg.concluido && !(reg.puzzle_id in concluidos)){
        concluidos[reg.puzzle_id] = reg.sem_ajuda === true;
        mudouConcluidos = true;
      }
    }
    if (mudouConcluidos){
      await loja.set(CHAVE_CONCLUIDOS, JSON.stringify(concluidos));
      if (typeof atualizarBadgeArquivo === "function") atualizarBadgeArquivo();
      if (typeof mostrarSequenciaNoTopo === "function") mostrarSequenciaNoTopo();
    }
  } catch(e){ /* falha silenciosa */ }
}
async function carregarProgresso(id){
  var s = await loja.get(chaveProgresso(id));
  if (!s) return null;
  try { return JSON.parse(s); } catch(e){ return null; }
}

/* ============ áudio ============ */
var som = new Audio(); som.preload = "none";
var CHAVE_VOLUME = "tugle:volume";
async function iniciarVolume(){
  var v = await loja.get(CHAVE_VOLUME);
  var valor = v !== null && !isNaN(parseFloat(v)) ? parseFloat(v) : 0.8;
  som.volume = valor;
  el("#volume").value = valor;
}
el("#volume").addEventListener("input", async function(){
  var valor = parseFloat(this.value);
  som.volume = valor;
  await loja.set(CHAVE_VOLUME, String(valor));
});
var temporizador = null, animacao = null;
function explodirParticulas(origem){
  if (!origem) return;
  var rect = origem.getBoundingClientRect();
  var cx = rect.left + rect.width/2, cy = rect.top + rect.height/2;
  var cores = ["var(--acento)", "var(--carvao)"];
  for (var i=0;i<14;i++){
    var p = document.createElement("div");
    p.className = "particula";
    var ang = (Math.PI*2/14)*i + (Math.random()-0.5)*0.4;
    var dist = 44 + Math.random()*30;
    p.style.setProperty("--dx", Math.cos(ang)*dist + "px");
    p.style.setProperty("--dy", Math.sin(ang)*dist + "px");
    p.style.left = cx + "px";
    p.style.top = cy + "px";
    p.style.background = cores[i % cores.length];
    document.body.appendChild(p);
    (function(no){ setTimeout(function(){ no.remove(); }, 700); })(p);
  }
}

function trocarIcone(simbolo){
  var icone = el("#disco-icone"), fundo = el("#b-tocar .disco-icone-fundo") || document.querySelector(".disco-icone-fundo");
  if (icone) icone.textContent = simbolo;
  if (fundo){
    fundo.classList.remove("pop"); void fundo.offsetWidth; fundo.classList.add("pop");
    setTimeout(function(){ fundo.classList.remove("pop"); }, 220);
  }
}
/* Cada toque no disco abre uma "geração" nova; os handlers de um toque
   antigo verificam a geração e não fazem nada se já houve outro toque ou
   uma paragem entretanto (assim não se acumulam entre excertos). */
var geracaoSom = 0, audioCarregado = null;
function pararSom(){
  geracaoSom++;
  som.onloadedmetadata = null; som.onplaying = null; som.onerror = null;
  som.pause(); clearTimeout(temporizador); cancelAnimationFrame(animacao);
  var barra = el("#barra-tempo-i"); if (barra) barra.style.width = "0";
  var barraCol = document.querySelector(".barra-tempo"); if (barraCol) barraCol.classList.remove("ativa");
  var disco = el("#b-tocar");
  if (disco){ disco.classList.remove("girar", "a-carregar"); disco.removeAttribute("aria-busy"); }
  trocarIcone("▶");
}
function falhaAudio(motivo){
  /* NotAllowedError: o browser (sobretudo o Safari do iPhone) não deixou
     tocar sem um toque do utilizador — basta tocar outra vez. O resto é,
     na prática, falha de rede ou do ficheiro. */
  var msg = motivo === "bloqueado"
    ? "Toca outra vez no disco para ouvir o excerto."
    : "Este excerto não abriu. Toca outra vez no disco para tentar de novo.";
  pararSom();
  el("#pista-texto").innerHTML = "<span>" + msg + "</span>";
  audioCarregado = null;
}
function tocar(entrada){
  if (!entrada || !entrada.audio) return;
  var disco = el("#b-tocar");
  /* segundo toque enquanto toca ou carrega = parar */
  if (!som.paused || (disco && disco.classList.contains("a-carregar"))){ pararSom(); return; }
  geracaoSom++; clearTimeout(temporizador); cancelAnimationFrame(animacao);
  var g = geracaoSom, dur = entrada.dur || 8, inicio = entrada.inicio || 0;
  function alvo(){ return Math.min(inicio, Math.max(0, (som.duration || 30) - 1)); }

  if (disco){ disco.classList.add("a-carregar"); disco.setAttribute("aria-busy", "true"); }

  som.onerror = function(){ if (g === geracaoSom) falhaAudio("rede"); };
  som.onloadedmetadata = function(){
    if (g !== geracaoSom) return;
    /* o fragmento #t= já deve ter posto o tempo certo; se o browser o
       ignorou, salta agora */
    try { if (Math.abs(som.currentTime - alvo()) > 0.5) som.currentTime = alvo(); } catch(e){}
  };
  /* o temporizador e a barra só arrancam quando o som sai mesmo — numa
     rede lenta o excerto não fica cortado */
  var arrancou = false;
  som.onplaying = function(){
    if (g !== geracaoSom || arrancou) return;
    arrancou = true;
    var barraCol = document.querySelector(".barra-tempo");
    if (disco){ disco.classList.remove("a-carregar"); disco.removeAttribute("aria-busy"); disco.classList.add("girar"); }
    if (barraCol) barraCol.classList.add("ativa");
    trocarIcone("❚❚");
    var t0 = Date.now(), barra = el("#barra-tempo-i");
    (function passo(){
      if (g !== geracaoSom) return;
      var f = Math.min(1, (Date.now()-t0)/(dur*1000));
      if (barra) barra.style.width = (f*100) + "%";
      if (f < 1) animacao = requestAnimationFrame(passo);
    })();
    temporizador = setTimeout(function(){ if (g === geracaoSom) pararSom(); }, dur*1000);
  };

  if (audioCarregado === entrada.audio && som.readyState >= 1){
    try { som.currentTime = alvo(); } catch(e){}
  } else {
    audioCarregado = entrada.audio;
    som.src = entrada.audio + "#t=" + inicio;
  }
  /* play() tem de ser chamado aqui, ainda dentro do toque — o iOS recusa
     se for chamado mais tarde (ex.: dentro de loadedmetadata) */
  var promessa;
  try { promessa = som.play(); } catch(e){ falhaAudio("rede"); return; }
  if (promessa && promessa.catch) promessa.catch(function(err){
    if (g !== geracaoSom) return;               /* já parado ou outro toque */
    if (err && err.name === "AbortError") return;
    falhaAudio(err && err.name === "NotAllowedError" ? "bloqueado" : "rede");
  });
}

/* ============ carregar e desenhar ============ */
async function carregar(p){
  pararSom();
  atual = p; celulas = {}; resposta = {}; sel = null; dir = "across";
  resolvido = {}; infos = {}; pendentes = {}; erroTemporario = {}; ajudaUsada = false; ajudaPorPalavra = {}; checksUsados = 0;
  el("#caixa-vitoria").innerHTML = "";
  if (!p || !p.grelha){ el("#grelha").innerHTML = ""; return; }
  p.grelha.colocadas.forEach(function(w){
    for (var i=0;i<tam(w);i++){
      var r=w.r+(w.dir==="down"?i:0), c=w.c+(w.dir==="across"?i:0), k=r+","+c;
      if (!celulas[k]) celulas[k] = { letra: w.palavra ? w.palavra[i] : null, num:null, across:null, down:null };
      celulas[k][w.dir] = w;
    }
    celulas[w.r+","+w.c].num = w.num;
  });

  var guardado = await carregarProgresso(p.id);
  if (guardado){
    resposta = guardado.resposta || {};
    resolvido = guardado.resolvido || {};
    ajudaUsada = !!guardado.ajudaUsada;
    ajudaPorPalavra = guardado.ajudaPorPalavra || {};
    checksUsados = guardado.checksUsados || 0;
    if (modoServidor()){
      var guardadas = guardado.infos || {};
      Object.keys(guardadas).forEach(function(id){ if (colocadaDe(id)) aplicarInfo(id, guardadas[id]); });
    }
  }
  if (modoServidor()) limparChavesAntigas();

  desenhar(); listarPistas();
  if (modoServidor()) reverificarGuardadas();
  var pr = p.grelha.colocadas[0];
  if (pr){ sel = { r:pr.r, c:pr.c }; dir = pr.dir; atualizar(); }
}
function entradaDe(w){
  if (!w || !atual) return null;
  for (var i=0;i<atual.entradas.length;i++) if (atual.entradas[i].id === w.entradaId) return atual.entradas[i];
  return null;
}
function colocadaDe(entradaId){
  if (!atual || !atual.grelha) return null;
  for (var i=0;i<atual.grelha.colocadas.length;i++) if (atual.grelha.colocadas[i].entradaId === entradaId) return atual.grelha.colocadas[i];
  return null;
}
/* Depois de o servidor confirmar (ou revelar) uma palavra: as letras
   passam a ser conhecidas, e a música aparece na pista e no disco. */
function aplicarInfo(entradaId, info){
  var w = colocadaDe(entradaId);
  if (!w || !info || typeof info.palavra !== "string" || info.palavra.length !== tam(w)) return;
  infos[entradaId] = { palavra: info.palavra, titulo: info.titulo || "", artista: info.artista || "", capa: info.capa || "" };
  celulasDe(w).forEach(function(p, i){ celulas[p.r+","+p.c].letra = info.palavra[i]; });
  var ent = entradaDe(w);
  if (ent){ ent.titulo = infos[entradaId].titulo; ent.artista = infos[entradaId].artista; ent.capa = infos[entradaId].capa; }
}
/* Progresso guardado por uma versão antiga (ids das faixas da Deezer) ou
   noutro dispositivo: tira o que já não corresponde a nenhuma palavra. */
function limparChavesAntigas(){
  [resolvido, ajudaPorPalavra].forEach(function(mapa){
    Object.keys(mapa).forEach(function(id){ if (!colocadaDe(id)) delete mapa[id]; });
  });
  Object.keys(resolvido).forEach(function(id){ if (!infos[id]) delete resolvido[id]; });
}
/* Palavras já cheias ao abrir (progresso antigo, ou vindo da conta sem a
   música): confirma-as todas num só pedido. */
async function reverificarGuardadas(){
  var pedidos = atual.grelha.colocadas.filter(function(w){
    if (infos[w.entradaId]) return false;
    return celulasDe(w).every(function(p){ return resposta[p.r+","+p.c]; });
  }).map(function(w){ return { entrada: w.entradaId, palavra: letrasEscritas(w) }; });
  if (!pedidos.length) return;
  var idPuzzle = atual.id;
  try {
    var res = (await pedirAoServidor("/verificar", { pedidos: pedidos })).resultados || {};
    if (!atual || atual.id !== idPuzzle) return;
    Object.keys(res).forEach(function(id){
      if (res[id].certa){ aplicarInfo(id, res[id]); resolvido[id] = true; }
    });
    atualizar();
  } catch(e){}
}
function letrasEscritas(w){
  return celulasDe(w).map(function(p){ return resposta[p.r+","+p.c] || ""; }).join("");
}
function palavraAtual(){
  if (!sel) return null;
  var cel = celulas[sel.r+","+sel.c];
  return cel ? (cel[dir] || cel.across || cel.down) : null;
}
function celulasDe(w){
  var out=[];
  for (var i=0;i<tam(w);i++) out.push({ r:w.r+(w.dir==="down"?i:0), c:w.c+(w.dir==="across"?i:0) });
  return out;
}
function ajustarTamanhoCelula(){
  var parede = document.querySelector(".parede");
  var estilo = parede ? getComputedStyle(parede) : null;
  var folga = estilo ? (parseFloat(estilo.paddingLeft) || 0) + (parseFloat(estilo.paddingRight) || 0) : 0;
  var larguraDisp = Math.min(parede ? parede.clientWidth - folga : 650, 900);
  var gap = 2;
  var porColuna = Math.floor((larguraDisp - gap * (atual.grelha.colunas - 1)) / atual.grelha.colunas);
  var tam;
  if (window.matchMedia("(max-width:640px)").matches){
    // telemóvel: as casas não descem abaixo de 30px (números legíveis);
    // se a grelha não couber, a parede desliza na horizontal
    tam = Math.max(30, Math.min(40, porColuna));
  } else {
    // ecrã largo: o gira-discos fica ao lado, por isso a grelha pode usar
    // quase toda a altura da janela; em tablet a página desliza na vertical
    var aoLado = window.matchMedia("(min-width:980px)").matches;
    var porLinha = aoLado
      ? Math.floor((window.innerHeight - 190 - gap * (atual.grelha.linhas - 1)) / atual.grelha.linhas)
      : 40;
    tam = Math.max(24, Math.min(40, porColuna, porLinha));
  }
  document.documentElement.style.setProperty("--cel", tam + "px");
}
/* Mantém a casa escolhida à vista: a parede desliza na horizontal quando a
   grelha é mais larga do que o ecrã, e enquanto se escreve a página acompanha
   na vertical (descontando o gira-discos colado ao topo e o teclado). */
function manterCasaVisivel(){
  if (!sel) return;
  var parede = document.querySelector(".parede");
  var casa = parede && parede.querySelector('.cel[data-k="' + sel.r + "," + sel.c + '"]');
  if (!casa) return;
  var rc = casa.getBoundingClientRect(), margem = rc.width + 4;
  if (parede.scrollWidth > parede.clientWidth + 1){
    var rp = parede.getBoundingClientRect();
    var limEsq = rp.left + parede.clientLeft, limDir = limEsq + parede.clientWidth;
    if (rc.left < limEsq + margem) parede.scrollLeft -= (limEsq + margem - rc.left);
    else if (rc.right > limDir - margem) parede.scrollLeft += (rc.right - (limDir - margem));
    rc = casa.getBoundingClientRect();
  }
  if (document.activeElement !== el("#fantasma")) return;
  var vv = window.visualViewport;
  var topo = vv ? vv.offsetTop : 0, fundo = vv ? vv.offsetTop + vv.height : window.innerHeight;
  var tocador = document.querySelector(".tocador");
  if (tocador){
    var rt = tocador.getBoundingClientRect();
    if (rt.left < rc.right && rt.right > rc.left && rt.top <= topo + 1 && rt.bottom > topo) topo = rt.bottom;
  }
  if (rc.top < topo + 8) window.scrollBy(0, rc.top - topo - 8);
  else if (rc.bottom > fundo - margem) window.scrollBy(0, rc.bottom - fundo + margem);
}
var redimensionamentoPendente = null;
window.addEventListener("resize", function(){
  clearTimeout(redimensionamentoPendente);
  redimensionamentoPendente = setTimeout(function(){
    if (atual && atual.grelha) ajustarTamanhoCelula();
  }, 120);
});

function desenhar(){
  ajustarTamanhoCelula();
  var g = el("#grelha"); g.innerHTML = "";
  g.style.gridTemplateColumns = "repeat("+atual.grelha.colunas+", var(--cel))";
  for (var r=0;r<atual.grelha.linhas;r++) for (var c=0;c<atual.grelha.colunas;c++){
    var k=r+","+c, d=criar("div","cel"); d.dataset.k=k;
    if (celulas[k]){
      d.className="cel viva";
      if (celulas[k].num) d.appendChild(criar("span","num",celulas[k].num));
      d.appendChild(criar("span","letra",""));
    }
    g.appendChild(d);
  }
  g.onclick = function(ev){
    var alvo = ev.target.closest(".cel.viva"); if (!alvo) return;
    var p = alvo.dataset.k.split(","), r=+p[0], c=+p[1], cel=celulas[alvo.dataset.k];
    if (sel && sel.r===r && sel.c===c) dir = (dir==="across" && cel.down) ? "down" : (cel.across?"across":"down");
    else if (!cel[dir]) dir = cel.across ? "across" : "down";
    sel = {r:r,c:c}; atualizar(); el("#fantasma").focus({preventScroll:true});
  };
}
function palavraTravada(w){ return !!(w && resolvido[w.entradaId]); }
function casaTravada(k){
  var c = celulas[k];
  return !!(c && ((c.across && resolvido[c.across.entradaId]) || (c.down && resolvido[c.down.entradaId])));
}

function atualizar(){
  var w = palavraAtual(), doPalavra = {};
  if (w) celulasDe(w).forEach(function(p){ doPalavra[p.r+","+p.c] = true; });
  document.querySelectorAll(".cel.viva").forEach(function(d){
    var k = d.dataset.k, cel = celulas[k];
    var travadaAqui = (cel.across && resolvido[cel.across.entradaId]) || (cel.down && resolvido[cel.down.entradaId]);
    d.classList.toggle("palavra", !!doPalavra[k] && !(sel && k===sel.r+","+sel.c));
    d.classList.toggle("foco", !!(sel && k===sel.r+","+sel.c) && !travadaAqui);
    d.classList.toggle("errada", !!erroTemporario[k]);
    d.classList.toggle("travada", !!travadaAqui);
    d.querySelector(".letra").textContent = resposta[k] || "";
  });
  manterCasaVisivel();

  var ent = entradaDe(w), travada = palavraTravada(w);

  el("#pista-etiqueta").textContent = w
    ? (w.num + " " + (w.dir==="across" ? "horizontal" : "vertical") + " · " + tam(w) + " letras")
    : "Escolhe uma casa";
  /* para leitores de ecrã: o campo invisível diz onde se está a escrever */
  el("#fantasma").setAttribute("aria-label", w
    ? (w.num + " " + (w.dir==="across" ? "horizontal" : "vertical") + ", " + tam(w) + " letras")
    : "Grelha: escolhe uma casa");

  if (travada && ent){
    var pistaEl = el("#pista-texto"); pistaEl.textContent = "";
    pistaEl.appendChild(criar("b", null, ent.titulo || ""));
    pistaEl.appendChild(document.createTextNode(" — " + (ent.artista || "")));
  }
  else if (ent && ent.pista) el("#pista-texto").textContent = ent.pista;
  else if (ent && ent.audio) el("#pista-texto").innerHTML = "<span>Sem pista escrita — ouve o excerto.</span>";
  else el("#pista-texto").innerHTML = "<span>Sem pista nesta entrada.</span>";

  var discoEl = el("#b-tocar"), centroEl = el("#disco-centro");
  discoEl.classList.toggle("inativo", !(ent && ent.audio));
  discoEl.setAttribute("aria-disabled", !(ent && ent.audio));
  if (travada && ent && ent.capa){
    centroEl.style.backgroundImage = "url(" + JSON.stringify(String(ent.capa)) + ")";
    discoEl.classList.add("tem-capa");
  } else {
    centroEl.style.backgroundImage = "";
    discoEl.classList.remove("tem-capa");
  }
  document.querySelectorAll(".pistas li").forEach(function(li){
    li.classList.toggle("ativa", !!w && li.dataset.w === w.dir+w.num);
    li.classList.toggle("feita", !!(li.dataset.entrada && resolvido[li.dataset.entrada]));
  });
  verificarVitoria();
  guardarProgresso();
}
function listarPistas(){
  ["across","down"].forEach(function(d){
    var ol = el(d==="across" ? "#lista-h" : "#lista-v"); ol.innerHTML = "";
    atual.grelha.colocadas.filter(function(w){ return w.dir===d; })
      .sort(function(a,b){ return a.num-b.num; })
      .forEach(function(w){
        var ent = entradaDe(w), li = criar("li");
        li.dataset.w = d + w.num; li.dataset.entrada = w.entradaId;
        li.appendChild(criar("b",null,w.num));
        li.appendChild(criar("span",null,(ent && ent.pista) ? ent.pista : (tam(w)+" letras")));
        li.onclick = function(){ sel={r:w.r,c:w.c}; dir=d; atualizar(); el("#fantasma").focus({preventScroll:true}); };
        ol.appendChild(li);
      });
  });
}

/* ============ escrita + verificação heardle ============ */
function avancar(passo){
  var w = palavraAtual(); if (!w || !sel) return;
  var cs = celulasDe(w);
  var i = cs.findIndex(function(p){ return p.r===sel.r && p.c===sel.c; });
  if (i+passo>=0 && i+passo<cs.length) sel = cs[i+passo];
}
function verificarSeCompleta(w){
  if (!w || resolvido[w.entradaId]) return;
  var cs = celulasDe(w);
  var cheia = cs.every(function(p){ return resposta[p.r+","+p.c] !== undefined; });
  if (!cheia) return;
  if (modoServidor()){
    if (pendentes[w.entradaId]) return;
    pendentes[w.entradaId] = true;
    var idPuzzle = atual.id;
    pedirAoServidor("/verificar", { pedidos: [{ entrada: w.entradaId, palavra: letrasEscritas(w) }] })
      .then(function(dados){
        delete pendentes[w.entradaId];
        if (!atual || atual.id !== idPuzzle) return;
        var r = (dados.resultados || {})[w.entradaId];
        if (!r) return;
        if (r.certa){ aplicarInfo(w.entradaId, r); acertouPalavra(w); }
        else errouPalavra(w, r.erradas || []);
      })
      .catch(function(){
        delete pendentes[w.entradaId];
        mostrarAvisoCheck("Sem ligação ao servidor para confirmar a palavra. Tenta outra vez.");
      });
    return;
  }
  var erradas = [];
  cs.forEach(function(p, i){ var k=p.r+","+p.c; if (resposta[k]!==celulas[k].letra) erradas.push(i); });
  if (!erradas.length) acertouPalavra(w);
  else errouPalavra(w, erradas);
}
function acertouPalavra(w){
  resolvido[w.entradaId] = true;
  atualizar();
  explodirParticulas(el("#b-tocar"));
  var discoAcerto = el("#b-tocar");
  if (discoAcerto){
    discoAcerto.classList.remove("acertou"); void discoAcerto.offsetWidth;
    discoAcerto.classList.add("acertou");
    setTimeout(function(){ discoAcerto.classList.remove("acertou"); }, 600);
  }
}
function errouPalavra(w, erradas){
  var cs = celulasDe(w);
  erradas.forEach(function(i){
    var p = cs[i]; if (!p) return;
    var k = p.r+","+p.c;
    if (!casaTravada(k)) erroTemporario[k] = true;
  });
  atualizar();
  setTimeout(function(){
    cs.forEach(function(p){
      var k = p.r+","+p.c;
      if (erroTemporario[k]){
        delete erroTemporario[k];
        if (!casaTravada(k)) delete resposta[k];
      }
    });
    sel = { r: cs[0].r, c: cs[0].c };
    atualizar();
  }, 650);
}
function escrever(l){
  if (!sel) return;
  var k = sel.r+","+sel.c; if (!celulas[k]) return;
  if (casaTravada(k)){ avancar(1); atualizar(); return; }
  var w = palavraAtual();
  resposta[k]=l;
  verificarSeCompleta(w);
  avancar(1); atualizar();
}
function apagar(){
  if (!sel) return;
  var k = sel.r+","+sel.c;
  if (casaTravada(k)) return;
  if (resposta[k]) delete resposta[k];
  else {
    avancar(-1);
    var kAnt = sel.r+","+sel.c;
    if (!casaTravada(kAnt)) delete resposta[kAnt];
  }
  atualizar();
}
function mover(dr,dc){
  var r=sel.r+dr, c=sel.c+dc;
  while (r>=0 && c>=0 && r<atual.grelha.linhas && c<atual.grelha.colunas){
    if (celulas[r+","+c]) return {r:r,c:c};
    r+=dr; c+=dc;
  }
  return sel;
}
function saltarPista(passo){
  var ordem = atual.grelha.colocadas.slice().sort(function(a,b){
    return (a.dir===b.dir) ? a.num-b.num : (a.dir==="across"?-1:1);
  });
  var w = palavraAtual();
  var i = ordem.findIndex(function(x){ return w && x.dir===w.dir && x.num===w.num; });
  var alvo = ordem[(i+passo+ordem.length)%ordem.length];
  sel={r:alvo.r,c:alvo.c}; dir=alvo.dir; atualizar();
}
document.addEventListener("keydown", function(ev){
  if (el("#vista-jogar").classList.contains("esconde")) return;
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName) && ev.target.id !== "fantasma") return;
  if (!sel) return;
  var t = ev.key;
  if (t.length === 1 && /[\wÀ-ÿ]/.test(t)){ var n = normalizar(t); if (n){ escrever(n); ev.preventDefault(); } }
  else if (t==="Backspace"){ apagar(); ev.preventDefault(); }
  else if (t==="ArrowRight"){ dir="across"; sel=mover(0,1); atualizar(); ev.preventDefault(); }
  else if (t==="ArrowLeft"){ dir="across"; sel=mover(0,-1); atualizar(); ev.preventDefault(); }
  else if (t==="ArrowDown"){ dir="down"; sel=mover(1,0); atualizar(); ev.preventDefault(); }
  else if (t==="ArrowUp"){ dir="down"; sel=mover(-1,0); atualizar(); ev.preventDefault(); }
  /* Tab só salta de pista com o foco na grelha; noutros sítios deixa o
     teclado sair normalmente */
  else if (t==="Tab"){ if (ev.target.id !== "fantasma") return; saltarPista(ev.shiftKey?-1:1); ev.preventDefault(); }
});
el("#fantasma").addEventListener("input", function(ev){
  var n = normalizar(ev.target.value); ev.target.value = "";
  if (n) escrever(n[n.length-1]);
});
/* ============ acções do jogo ============ */
el("#b-tocar").addEventListener("click", function(){
  if (this.classList.contains("inativo")) return;
  var w = palavraAtual(), ent = entradaDe(w);
  if (!ent || !ent.audio) return;
  tocar({ audio: ent.audio, dur: ent.dur||8, inicio: ent.inicio||0 });
});
el("#b-tocar").addEventListener("keydown", function(ev){
  if (ev.key === "Enter" || ev.key === " "){ ev.preventDefault(); this.click(); }
});
el("#b-limpar").onclick = function(){
  if (!atual) return;
  el("#cortina-confirmar-limpar").classList.add("aberta");
  el("#confirmar-limpar").classList.add("aberta");
};
function fecharConfirmarLimpar(){
  el("#cortina-confirmar-limpar").classList.remove("aberta");
  el("#confirmar-limpar").classList.remove("aberta");
}
el("#b-cancelar-limpar").onclick = fecharConfirmarLimpar;
el("#cortina-confirmar-limpar").onclick = fecharConfirmarLimpar;
el("#b-confirmar-limpar").onclick = function(){
  resposta = {}; resolvido = {}; infos = {}; erroTemporario = {}; ajudaUsada = false; ajudaPorPalavra = {}; checksUsados = 0;
  atualizar();
  fecharConfirmarLimpar();
};

/* ============ check: três níveis de ajuda ============ */
function mostrarAvisoCheck(msg){
  var pistaEl = el("#pista-texto"); pistaEl.textContent = "";
  pistaEl.appendChild(criar("span", null, msg));
  irPara("jogar");
}
function checksEsgotados(){
  if (checksUsados >= LIMITE_CHECKS){
    mostrarAvisoCheck("Já usaste as "+LIMITE_CHECKS+" ajudas disponíveis para este puzzle.");
    return true;
  }
  return false;
}
function revelarLetra(){
  if (checksEsgotados()) return;
  var w = palavraAtual();
  if (!w){ mostrarAvisoCheck("Escolhe uma casa da grelha primeiro."); return; }
  if (palavraTravada(w)){ mostrarAvisoCheck("Essa palavra já está resolvida."); return; }
  var cs = celulasDe(w);
  if (modoServidor()){
    pedirAoServidor("/revelar", { entrada: w.entradaId, tipo: "letra", letras: cs.map(function(p){ return resposta[p.r+","+p.c] || ""; }) })
      .then(function(r){
        if (r.completa){ mostrarAvisoCheck("Já tens essa palavra toda certa."); return; }
        var p = cs[r.indice]; if (!p || !r.letra) return;
        resposta[p.r+","+p.c] = r.letra;
        ajudaUsada = true; ajudaPorPalavra[w.entradaId] = true; checksUsados++;
        verificarSeCompleta(w); atualizar(); irPara("jogar");
      })
      .catch(function(){ mostrarAvisoCheck("Sem ligação ao servidor. Tenta outra vez."); });
    return;
  }
  var faltam = cs.filter(function(p){ var k=p.r+","+p.c; return resposta[k] !== celulas[k].letra; });
  if (!faltam.length){ mostrarAvisoCheck("Já tens essa palavra toda certa."); return; }
  var alvo = faltam[Math.floor(Math.random()*faltam.length)];
  var k = alvo.r+","+alvo.c;
  resposta[k] = celulas[k].letra;
  ajudaUsada = true;
  ajudaPorPalavra[w.entradaId] = true;
  checksUsados++;
  verificarSeCompleta(w);
  atualizar();
  irPara("jogar");
}
function revelarPalavra(){
  if (checksEsgotados()) return;
  var w = palavraAtual();
  if (!w){ mostrarAvisoCheck("Escolhe uma casa da grelha primeiro."); return; }
  if (modoServidor()){
    if (palavraTravada(w)){ mostrarAvisoCheck("Essa palavra já está resolvida."); return; }
    revelarDoServidor([w]).then(function(){
      ajudaUsada = true; checksUsados++; atualizar(); irPara("jogar");
    }).catch(function(){ mostrarAvisoCheck("Sem ligação ao servidor. Tenta outra vez."); });
    return;
  }
  celulasDe(w).forEach(function(p){ resposta[p.r+","+p.c] = celulas[p.r+","+p.c].letra; });
  resolvido[w.entradaId] = true;
  ajudaUsada = true;
  ajudaPorPalavra[w.entradaId] = true;
  checksUsados++;
  atualizar();
  irPara("jogar");
}
function revelarPuzzle(){
  if (checksEsgotados()) return;
  if (!atual || !atual.grelha){ mostrarAvisoCheck("Ainda não há puzzle carregado."); return; }
  if (modoServidor()){
    var porFazer = atual.grelha.colocadas.filter(function(w){ return !resolvido[w.entradaId]; });
    revelarDoServidor(porFazer).then(function(){
      ajudaUsada = true; checksUsados++; atualizar(); irPara("jogar");
    }).catch(function(){ mostrarAvisoCheck("Sem ligação ao servidor. Tenta outra vez."); });
    return;
  }
  atual.grelha.colocadas.forEach(function(w){
    celulasDe(w).forEach(function(p){ resposta[p.r+","+p.c] = celulas[p.r+","+p.c].letra; });
    resolvido[w.entradaId] = true;
    ajudaPorPalavra[w.entradaId] = true;
  });
  ajudaUsada = true;
  checksUsados++;
  atualizar();
  irPara("jogar");
}
async function revelarDoServidor(palavras){
  var idPuzzle = atual.id;
  var respostas = await Promise.all(palavras.map(function(w){
    return pedirAoServidor("/revelar", { entrada: w.entradaId, tipo: "palavra" });
  }));
  if (!atual || atual.id !== idPuzzle) return;
  palavras.forEach(function(w, i){
    aplicarInfo(w.entradaId, respostas[i]);
    celulasDe(w).forEach(function(p){ resposta[p.r+","+p.c] = celulas[p.r+","+p.c].letra; });
    resolvido[w.entradaId] = true;
    ajudaPorPalavra[w.entradaId] = true;
  });
}
function fecharMenuCheck(){
  el("#check-menu").classList.remove("aberto");
  el("#b-check-menu").setAttribute("aria-expanded", "false");
}
el("#b-check-menu").onclick = function(ev){
  ev.stopPropagation();
  var aberto = el("#check-menu").classList.toggle("aberto");
  this.setAttribute("aria-expanded", aberto ? "true" : "false");
  if (aberto) atualizarContagemChecks();
};
function atualizarContagemChecks(){
  var restam = Math.max(0, LIMITE_CHECKS - checksUsados);
  el("#check-contagem").textContent = restam > 0
    ? restam + " de " + LIMITE_CHECKS + " ajudas restantes"
    : "Sem mais ajudas para este puzzle";
  ["#b-check-letra","#b-check-palavra","#b-check-puzzle"].forEach(function(sel){
    el(sel).disabled = restam <= 0;
    el(sel).style.opacity = restam <= 0 ? .35 : 1;
    el(sel).style.cursor = restam <= 0 ? "default" : "pointer";
  });
}
document.addEventListener("click", function(ev){
  if (!ev.target.closest(".check-dropdown")) fecharMenuCheck();
});
document.addEventListener("keydown", function(ev){ if (ev.key === "Escape") fecharMenuCheck(); });
el("#b-check-letra").onclick = function(){ fecharMenuCheck(); revelarLetra(); };
el("#b-check-palavra").onclick = function(){ fecharMenuCheck(); revelarPalavra(); };
el("#b-check-puzzle").onclick = function(){ fecharMenuCheck(); revelarPuzzle(); };

function verificarVitoria(){
  var total = atual.grelha.colocadas.length;
  var feitas = Object.keys(resolvido).length;
  var caixa = el("#caixa-vitoria");
  if (total && feitas >= total){
    if (!caixa.innerHTML){
      montarEcraDeVitoria(caixa);
      marcarConcluido(atual.id, !ajudaUsada);
    }
  } else caixa.innerHTML = "";
}

async function montarEcraDeVitoria(caixa){
  // o ecrã monta-se antes de marcarConcluido gravar este puzzle: conta-o já
  var concluidosAgora = await concluidosGuardados();
  if (!(atual.id in concluidosAgora)) concluidosAgora[atual.id] = !ajudaUsada;
  var streak = TugleComum.sequencia(concluidosAgora).atual;
  var numero = TugleComum.numeroPuzzle(atual.id);
  var ehHoje = atual.id === TugleComum.hojeLisboa();
  var ajudas = contarAjudas();
  caixa.innerHTML =
    '<div class="vitoria">'+
      '<h2>Puzzle completo</h2>'+
      '<p>'+(ajudas === 0 ? "Todas as entradas resolvidas, sem ajuda nenhuma." : "Com ajuda pelo caminho — o de amanhã corre sem.")+'</p>'+
      '<div class="vitoria-numeros">'+
        (numero ? '<div class="vitoria-num"><b>#'+numero+'</b><span>puzzle</span></div>' : '')+
        '<div class="vitoria-num"><b>'+ajudas+'</b><span>ajuda'+(ajudas===1?'':'s')+'</span></div>'+
        (streak > 0 ? '<div class="vitoria-num"><b>🔥 '+streak+'</b><span>dia'+(streak===1?'':'s')+' seguido'+(streak===1?'':'s')+'</span></div>' : '')+
      '</div>'+
      '<div class="vitoria-acoes">'+
        '<button class="btn" id="b-partilhar-resultado">Partilhar resultado</button>'+
        (ehHoje ? '<span class="vitoria-proximo" id="vitoria-proximo" aria-live="off"></span>' : '')+
      '</div>'+
      '<div class="recapitulacao" id="recapitulacao"></div>'+
    '</div>';
  if (ehHoje) TugleComum.contagemAoVivo(el("#vitoria-proximo"), "Próximo Tugle em ");

  var lista = el("#recapitulacao");
  atual.entradas.forEach(function(e){
    var linha = criar("div","recap-item");
    if (e.capa){ var img = criar("img"); img.src = e.capa; img.alt = ""; linha.appendChild(img); }
    var texto = criar("div","recap-texto");
    texto.appendChild(criar("div","recap-titulo", e.titulo || e.resposta || ""));
    texto.appendChild(criar("div","recap-artista", e.artista || ""));
    linha.appendChild(texto);
    lista.appendChild(linha);
  });

  el("#b-partilhar-resultado").onclick = function(){ partilharResultado(streak); };
}

function contarAjudas(){
  return atual.grelha.colocadas.filter(function(w){ return ajudaPorPalavra[w.entradaId]; }).length;
}

function textoDePartilha(streak){
  var ordem = atual.grelha.colocadas.slice().sort(function(a,b){
    return (a.dir===b.dir) ? a.num-b.num : (a.dir==="across"?-1:1);
  });
  var quadrados = ordem.map(function(w){ return ajudaPorPalavra[w.entradaId] ? "🟨" : "🟩"; });
  var linhasEmoji = [];
  for (var i=0;i<quadrados.length;i+=8) linhasEmoji.push(quadrados.slice(i,i+8).join(""));
  var numero = TugleComum.numeroPuzzle(atual.id);
  var data = atual.data ? atual.data.split("-").reverse().slice(0,2).join("/") : "";
  var titulo = "Tugle" + (numero ? " #" + numero : "") + (data ? " · " + data : "") + " 🎵";
  var ajudas = contarAjudas();
  var resumo = ordem.length + "/" + ordem.length + " · " + (ajudas === 0 ? "sem ajudas" : ajudas + " ajuda" + (ajudas===1?"":"s"));
  if (streak > 1) resumo += " · 🔥 " + streak;
  return titulo + "\n" + linhasEmoji.join("\n") + "\n" + resumo + "\n" + location.origin.replace(/^https?:\/\//, "");
}

async function partilharResultado(streak){
  var texto = textoDePartilha(streak);
  var b = el("#b-partilhar-resultado");
  function avisar(msg){ if (b){ var o = "Partilhar resultado"; b.textContent = msg; setTimeout(function(){ b.textContent = o; }, 2200); } }
  // no telemóvel abre a folha de partilha nativa (WhatsApp, Instagram…)
  var tactil = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
  if (tactil && navigator.share){
    try { await navigator.share({ text: texto }); return; }
    catch(e){ if (e && e.name === "AbortError") return; }
  }
  try { await navigator.clipboard.writeText(texto); avisar("Copiado!"); }
  catch(e){ window.prompt("Copia o teu resultado:", texto); }
}

async function calcularSequencia(){
  return TugleComum.sequencia(await concluidosGuardados());
}
async function calcularStreak(){
  return (await calcularSequencia()).atual;
}

function paraBase64(t){
  return btoa(String.fromCharCode.apply(null,new TextEncoder().encode(t)))
    .replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
}
function deBase64(b){
  var s = atob(b.replace(/-/g,"+").replace(/_/g,"/")), arr = new Uint8Array(s.length);
  for (var i=0;i<s.length;i++) arr[i]=s.charCodeAt(i);
  return new TextDecoder().decode(arr);
}
el("#b-partilhar").onclick = function(){
  if (!atual) return;
  var url;
  var partesId = String(atual.id).split("--");
  if (/^\d{4}-\d{2}-\d{2}$/.test(atual.id)){
    // puzzle do dia — já existe no servidor, só precisa da data
    url = location.origin + location.pathname + "#d=" + atual.id;
  } else if (partesId.length === 3 && /^\d{4}-\d{2}-\d{2}$/.test(partesId[0])){
    // puzzle de um modo por década — também já existe no servidor
    url = location.origin + "/jogar/modo/" + partesId[1] + "/" + partesId[2];
  } else {
    // puzzle efémero (modo livre, sem década) — não está gravado no
    // servidor, por isso tem de viajar inteiro; tira a capa (o campo
    // mais pesado) para encurtar o máximo possível
    var leve = JSON.parse(JSON.stringify(atual));
    (leve.entradas || []).forEach(function(e){ delete e.capa; });
    url = location.origin + location.pathname + "#p=" + paraBase64(JSON.stringify(leve));
  }
  if (navigator.clipboard) navigator.clipboard.writeText(url).then(function(){
    el("#pista-texto").innerHTML = "<span>Link copiado. Quem o abrir joga este puzzle.</span>";
  });
};

/* ============ puzzle de hoje (via backend) ============ */
function desduplicarPuzzles(){
  puzzles = puzzles.filter(function(x, idx){
    return puzzles.findIndex(function(y){ return y.id===x.id; }) === idx;
  });
}
async function buscarPuzzleHoje(silencioso){
  if (!silencioso) el("#pista-texto").innerHTML = "<span>A ir buscar o puzzle de hoje…</span>";
  try {
    var base = baseURL();
    var r = await fetch(base + "/puzzle/hoje");
    if (!r.ok) throw new Error("estado "+r.status);
    var p = await r.json();
    p.entradas.forEach(function(e){ if (e.audio && e.audio.indexOf("http")!==0) e.audio = base + e.audio; });
    var i = puzzles.findIndex(function(x){ return x.id===p.id; });
    if (i>-1) puzzles[i] = p; else puzzles.unshift(p);
    desduplicarPuzzles();
    await guardar(); encherSelects();
    el("#sel-puzzle").value = p.id;
    await carregar(p);
    return true;
  } catch(e){
    if (!silencioso) el("#pista-texto").innerHTML = "<span>Não consegui ir buscar o puzzle de hoje. Se estás a testar localmente, configura o servidor na aba Editor.</span>";
    return false;
  }
}
el("#b-hoje").onclick = function(){ buscarPuzzleHoje(false); };

/* ============ persistência ============ */
async function guardar(){ await loja.set(CHAVE, JSON.stringify(puzzles)); }
function encherSelects(){
  [["#sel-puzzle", function(p){ carregar(p); }]
  ].forEach(function(par){
    var s = el(par[0]), antes = s.value;
    s.innerHTML = "";
    puzzles.forEach(function(p){ var o = criar("option",null,p.nome||"Sem nome"); o.value=p.id; s.appendChild(o); });
    if (antes) s.value = antes;
    s.onchange = function(){
      var p = puzzles.filter(function(x){ return x.id===s.value; })[0];
      if (p) par[1](p);
    };
  });
}

function mostrarEsqueleto(){
  var g = el("#grelha");
  g.style.gridTemplateColumns = "repeat(14, var(--cel))";
  g.innerHTML = "";
  var padrao = [1,1,1,0,1,1,0,1,1,1,0,1,1,0, 0,1,0,0,1,0,0,1,0,1,0,1,0,1,
                1,1,1,1,1,0,1,1,1,1,1,1,0,1, 0,1,0,0,1,0,0,0,1,0,0,1,0,0,
                1,1,0,1,1,1,1,1,1,0,1,1,1,1];
  padrao.forEach(function(v){
    var d = criar("div", v ? "cel viva esqueleto" : "cel");
    g.appendChild(d);
  });
}

/* ============ puzzle de arranque ============ */
function puzzleExemplo(){
  var linhas = [
    ["Amália ___, a voz maior do fado","AMALIA"],
    ["Vila morena de Zeca Afonso","GRANDOLA"],
    ["___ & Pontapés, de \u201CA Minha Casinha\u201D","XUTOS"],
    ["Rui ___, autor de \u201CPorto Sentido\u201D","VELOSO"],
    ["___ Violeta, banda portuense de \u201COuvi Dizer\u201D","ORNATOS"],
    ["Fadista da Mouraria, só o nome próprio","MARIZA"],
    ["Banda de Cascais de \u201CSou Como Um Rio\u201D","DELFINS"],
    ["Clássico dos GNR sobre areia","DUNAS"],
    ["Salvador ___, vencedor da Eurovisão em 2017","SOBRAL"],
    ["Fadista, filha de Teresa Siqueira","CARMINHO"],
    ["Sérgio ___, de \u201CCom Um Brilhozinho nos Olhos\u201D","GODINHO"]
  ];
  var p = { id:id(), nome:"Estreia — clássicos portugueses",
    entradas: linhas.map(function(l){ return { id:id(), resposta:l[1], pista:l[0], audio:"", inicio:0, dur:8 }; }) };
  var g = gerarGrelha(p.entradas);
  p.grelha = { linhas:g.linhas, colunas:g.colunas, colocadas:g.colocadas };
  return p;
}

/* ============ navegação ============ */
function irPara(v){
  document.querySelectorAll(".aba").forEach(function(x){ x.classList.toggle("ativa", x.dataset.vista===v); });
  ["jogar","editor","sobre","contacto"].forEach(function(nome){
    var s = el("#vista-"+nome);
    if (s) s.classList.toggle("esconde", nome!==v);
  });
  pararSom();
}
document.querySelectorAll(".aba[data-vista]").forEach(function(b){
  b.onclick = function(){ irPara(b.dataset.vista); };
});

/* ============ modos de jogo ============ */
var escolhaModo = { origem: "todos", decada: "" };
var opcoesModoCarregadas = false;

function selecionarBotaoModo(grupo, valor){
  grupo.querySelectorAll("[data-valor]").forEach(function(b){
    b.classList.toggle("ativo", b.dataset.valor === valor);
  });
}
function ligarGrupoModo(grupo){
  grupo.addEventListener("click", function(ev){
    var b = ev.target.closest("[data-valor]");
    if (!b) return;
    escolhaModo[grupo.dataset.tipo] = b.dataset.valor;
    selecionarBotaoModo(grupo, b.dataset.valor);
  });
}
["#botoes-origem","#botoes-decada"].forEach(function(sel){ ligarGrupoModo(el(sel)); });

async function carregarOpcoesModo(){
  if (opcoesModoCarregadas) return;
  try {
    var r = await fetch(baseURL() + "/opcoes-modo");
    if (!r.ok) throw new Error("estado "+r.status);
    var d = await r.json();
    var grupoDecada = el("#botoes-decada");
    var temasConhecidos = { "1990":"tema-1990", "2000":"tema-2000", "2010":"tema-2010", "2020":"tema-2020" };
    (d.decadas || []).forEach(function(dec){
      var tema = temasConhecidos[String(dec)] || "tema-outro";
      var b = criar("button","decada-item "+tema);
      var span = criar("span",null,"'"+String(dec).slice(-2));
      b.appendChild(span);
      b.dataset.valor = dec;
      grupoDecada.appendChild(b);
    });
    opcoesModoCarregadas = true;
  } catch(e){
    el("#estado-modos").innerHTML = '<div class="aviso mau">Não consegui ir buscar os filtros disponíveis.</div>';
  }
}
function fecharMenuModos(){
  el("#menu-modos").classList.remove("aberto");
  el("#b-tab-modos").setAttribute("aria-expanded", "false");
}
el("#b-tab-modos").onclick = function(ev){
  ev.stopPropagation();
  var aberto = el("#menu-modos").classList.toggle("aberto");
  this.setAttribute("aria-expanded", aberto ? "true" : "false");
  if (aberto) carregarOpcoesModo();
};
document.addEventListener("click", function(ev){
  if (!ev.target.closest("#menu-modos") && !ev.target.closest("#b-tab-modos")) fecharMenuModos();
});
document.addEventListener("keydown", function(ev){ if (ev.key === "Escape") fecharMenuModos(); });

el("#botoes-decada").addEventListener("click", function(ev){
  var alvo = ev.target.closest("[data-valor]");
  if (!alvo) return;
  var decadaEscolhida = alvo.dataset.valor || "todas";
  fecharMenuModos();
  location.href = "/jogar/modo/" + escolhaModo.origem + "/" + decadaEscolhida;
});

/* ============ painel lateral do arquivo ============ */
var CHAVE_CONCLUIDOS = "tugle:concluidos";
async function concluidosGuardados(){
  var s = await loja.get(CHAVE_CONCLUIDOS);
  if (!s) return {};
  try {
    var dados = JSON.parse(s);
    if (Array.isArray(dados)){ // formato antigo: só uma lista de ids
      var convertido = {};
      dados.forEach(function(id){ convertido[id] = null; }); // não sabemos se teve ajuda
      return convertido;
    }
    return dados || {};
  } catch(e){ return {}; }
}
async function marcarConcluido(puzzleId, semAjuda){
  if (!puzzleId) return;
  var dados = await concluidosGuardados();
  if (!(puzzleId in dados)){
    dados[puzzleId] = !!semAjuda;
    await loja.set(CHAVE_CONCLUIDOS, JSON.stringify(dados));
    if (typeof atualizarBadgeArquivo === "function") atualizarBadgeArquivo();
    if (typeof mostrarSequenciaNoTopo === "function") mostrarSequenciaNoTopo();
  }
}
async function carregarArquivo(){
  var caixa = el("#estado-arquivo"), lista = el("#lista-arquivo");
  lista.innerHTML = "";
  caixa.innerHTML = '<div class="aviso neutro">A carregar…</div>';
  try {
    var base = baseURL();
    var r = await fetch(base + "/puzzles");
    if (!r.ok) throw new Error("estado "+r.status);
    var itens = await r.json();
    var concluidos = await concluidosGuardados();
    caixa.innerHTML = "";
    if (!itens.length){ caixa.innerHTML = '<div class="aviso neutro">Ainda não há puzzles guardados.</div>'; return; }
    itens.forEach(function(item){
      var li = criar("li");
      li.style.cssText = "display:flex;justify-content:space-between;align-items:center;padding:11px 2px;border-bottom:1px solid var(--linha);cursor:pointer;font-size:14px";
      li.appendChild(criar("span",null,item.nome));
      var marca = criar("span",null, (item.data in concluidos) ? "concluído" : "");
      marca.style.cssText = "font:600 10px/1 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--acento)";
      li.appendChild(marca);
      li.onclick = function(){ abrirDoArquivo(item.data); };
      lista.appendChild(li);
    });
  } catch(e){
    caixa.innerHTML = '<div class="aviso mau">Não consegui ir buscar a lista. Confirma o servidor.</div>';
  }
}
async function abrirDoArquivo(data){
  var base = baseURL();
  el("#estado-arquivo").innerHTML = '<div class="aviso neutro">A abrir…</div>';
  try {
    var r = await fetch(base + "/puzzle/" + data);
    if (!r.ok) throw new Error("estado "+r.status);
    var p = await r.json();
    p.entradas.forEach(function(e){ if (e.audio && e.audio.indexOf("http")!==0) e.audio = base + e.audio; });
    var i = puzzles.findIndex(function(x){ return x.id===p.id; });
    if (i>-1) puzzles[i] = p; else puzzles.unshift(p);
    desduplicarPuzzles();
    await guardar(); encherSelects();
    el("#sel-puzzle").value = p.id;
    carregar(p);
    document.querySelector('[data-vista="jogar"]').click();
    fecharLateral();
  } catch(e){
    el("#estado-arquivo").innerHTML = '<div class="aviso mau">Não consegui abrir esse dia.</div>';
  }
}
function abrirLateral(){
  el("#cortina").classList.add("aberta");
  el("#lateral").classList.add("aberta");
  carregarArquivo();
}
function fecharLateral(){
  el("#cortina").classList.remove("aberta");
  el("#lateral").classList.remove("aberta");
}
el("#b-abrir-arquivo-barra").onclick = abrirLateral;
el("#b-fechar-arquivo").onclick = fecharLateral;
el("#cortina").onclick = fecharLateral;
document.addEventListener("keydown", function(ev){
  if (ev.key === "Escape") fecharLateral();
});

/* ============ tema claro/escuro ============ */
(function(){
  function icones(){
    var escuro = document.documentElement.getAttribute("data-tema") === "escuro";
    el("#icone-tema-sol").style.display = escuro ? "none" : "block";
    el("#icone-tema-lua").style.display = escuro ? "block" : "none";
  }
  icones();
  el("#b-tema").onclick = function(){
    var escuroAgora = document.documentElement.getAttribute("data-tema") === "escuro";
    var novo = escuroAgora ? "claro" : "escuro";
    if (novo === "escuro") document.documentElement.setAttribute("data-tema", "escuro");
    else document.documentElement.removeAttribute("data-tema");
    try { localStorage.setItem("tugle:tema", novo); } catch(e){}
    icones();
  };
})();

/* ============ estatísticas pessoais + conta + lista de amigos ============ */
var CHAVE_CODIGO_JOGADOR = "tugle:codigo-jogador";
var CHAVE_CONTA_TOKEN = "tugle:conta-token";
var CHAVE_AMIGOS = "tugle:amigos";
var CHAVE_SEGREDO_JOGADOR = "tugle:segredo-jogador";
/* Escapa um valor para o pôr dentro de HTML (texto ou atributo). Nomes e
   códigos vêm de outros jogadores — nunca podem entrar crus no innerHTML. */
function esc(v){
  return String(v == null ? "" : v).replace(/[&<>"']/g, function(c){
    return { "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" }[c];
  });
}
/* O servidor entrega um segredo na primeira escrita de cada código; sem
   ele (ou sem a sessão da conta) não aceita alterar esse código. Guarda-se
   por código, para o de um jogador sem conta não se misturar com o da conta. */
async function segredosGuardados(){
  var s = await loja.get(CHAVE_SEGREDO_JOGADOR);
  if (!s) return {};
  try { var m = JSON.parse(s); return (m && typeof m === "object" && !Array.isArray(m)) ? m : {}; } catch(e){ return {}; }
}
async function guardarSegredo(codigo, segredo){
  var m = await segredosGuardados();
  m[codigo] = segredo;
  await loja.set(CHAVE_SEGREDO_JOGADOR, JSON.stringify(m));
}
/* Pedidos que alteram um código (estatísticas, amizades): levam o segredo
   e, com sessão iniciada, o token da conta. Vão um de cada vez — se dois
   saíssem juntos antes de haver segredo, o segundo era recusado (403). */
var filaEscritasJogador = Promise.resolve();
function escritaJogador(codigo, caminho, metodo, corpo){
  var pedido = filaEscritasJogador.then(async function(){
    var cabecalhos = { "Content-Type": "application/json" };
    var segredo = (await segredosGuardados())[codigo];
    if (segredo) cabecalhos["X-Jogador-Segredo"] = segredo;
    var token = await loja.get(CHAVE_CONTA_TOKEN);
    if (token) cabecalhos["Authorization"] = "Bearer " + token;
    var r = await fetch(baseURL() + caminho, { method: metodo, headers: cabecalhos, body: JSON.stringify(corpo) });
    if (r.ok){
      try { var dados = await r.clone().json(); if (dados && dados.segredo) await guardarSegredo(codigo, dados.segredo); } catch(e){}
    }
    return r;
  });
  filaEscritasJogador = pedido.catch(function(){});
  return pedido;
}
function gerarCodigo(){
  var letras = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789", c = "";
  for (var i=0;i<6;i++) c += letras[Math.floor(Math.random()*letras.length)];
  return c;
}
var contaAtual = null;   // {email, codigo, nome} quando há sessão iniciada, senão null
var modoConta = "entrar"; // ou "registar"
async function obterCodigoProprio(){
  if (contaAtual) return contaAtual.codigo;
  var c = await loja.get(CHAVE_CODIGO_JOGADOR);
  if (!c){ c = gerarCodigo(); await loja.set(CHAVE_CODIGO_JOGADOR, c); }
  return c;
}
async function carregarConta(){
  var token = await loja.get(CHAVE_CONTA_TOKEN);
  if (!token){ contaAtual = null; return; }
  try {
    var r = await fetch(baseURL() + "/conta/eu", { headers: { "Authorization": "Bearer " + token } });
    if (!r.ok){ contaAtual = null; await loja.remove(CHAVE_CONTA_TOKEN); return; }
    contaAtual = await r.json();
  } catch(e){ contaAtual = null; }
}
function renderConta(){
  var caixa = el("#conteudo-conta");
  if (contaAtual){
    el("#titulo-conta").textContent = "A tua conta";
    caixa.innerHTML = '<p class="ajuda" style="margin:0 0 10px">Sessão iniciada como <strong>'+esc(contaAtual.nome)+'</strong> ('+esc(contaAtual.email)+').</p>'
      + '<button class="btn suave" id="b-sair-conta" style="width:auto;white-space:nowrap">Terminar sessão</button>';
    el("#b-sair-conta").onclick = async function(){
      var token = await loja.get(CHAVE_CONTA_TOKEN);
      try { await fetch(baseURL() + "/conta/sair", { method:"POST", headers:{"Authorization":"Bearer "+token} }); } catch(e){}
      await loja.remove(CHAVE_CONTA_TOKEN);
      contaAtual = null;
      renderConta();
      el("#codigo-jogador").textContent = await obterCodigoProprio();
      renderListaAmigos();
      atualizarBotaoConta();
    };
    return;
  }
  var ehRegisto = modoConta === "registar";
  el("#titulo-conta").textContent = ehRegisto ? "Criar conta" : "Entrar";
  var html = '<p class="ajuda" style="margin:0 0 10px">'
    + (ehRegisto ? 'Cria uma conta para o teu código e os teus amigos te seguirem para outro dispositivo.' : 'Já tens conta? Inicia sessão.')
    + '</p>';
  if (ehRegisto){
    html += '<input id="input-conta-nome" placeholder="O teu nome" maxlength="24" '
      + 'style="width:100%;margin-bottom:8px;padding:9px 10px;border:1px solid var(--linha-forte);border-radius:3px;background:var(--osso);color:var(--carvao);font:400 13px/1 var(--sans)">';
  }
  html += '<input id="input-conta-email" type="email" placeholder="Email" '
    + 'style="width:100%;margin-bottom:8px;padding:9px 10px;border:1px solid var(--linha-forte);border-radius:3px;background:var(--osso);color:var(--carvao);font:400 13px/1 var(--sans)">';
  html += '<input id="input-conta-password" type="password" placeholder="Password" '
    + 'style="width:100%;margin-bottom:6px;padding:9px 10px;border:1px solid var(--linha-forte);border-radius:3px;background:var(--osso);color:var(--carvao);font:400 13px/1 var(--sans)">';
  html += '<p style="margin:0 0 12px;font:400 12px/1.4 var(--sans);color:rgba(var(--tinta-rgb),.62)">'
    + '<a href="#" id="b-alternar-modo-conta" style="color:inherit;text-decoration:underline;text-underline-offset:2px">'
    + (ehRegisto ? 'Já tens conta? Entra' : 'Não tens conta? Cria uma') + '</a></p>';
  html += '<div id="aviso-conta" style="font-size:12.5px;margin-bottom:8px"></div>';
  html += '<button class="btn primario" id="b-conta-submeter">'+(ehRegisto?'Criar conta':'Entrar')+'</button>';
  caixa.innerHTML = html;

  el("#b-alternar-modo-conta").onclick = function(ev){ ev.preventDefault(); modoConta = ehRegisto ? "entrar" : "registar"; renderConta(); };
  el("#b-conta-submeter").onclick = async function(){
    var aviso = el("#aviso-conta");
    var email = (el("#input-conta-email").value || "").trim();
    var password = el("#input-conta-password").value || "";
    if (!email || !password){ aviso.textContent = "Preenche o email e a password."; return; }
    aviso.textContent = ehRegisto ? "A criar conta…" : "A entrar…";
    try {
      var corpo = ehRegisto
        ? { email: email, password: password, nome: (el("#input-conta-nome").value || "Jogador").trim() || "Jogador" }
        : { email: email, password: password };
      var r = await fetch(baseURL() + "/conta/" + (ehRegisto ? "registar" : "entrar"), {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo),
      });
      var dados = await r.json();
      if (!r.ok){ aviso.textContent = dados.detail || "Não foi possível continuar."; return; }
      await loja.set(CHAVE_CONTA_TOKEN, dados.token);
      contaAtual = { email: dados.email, codigo: dados.codigo, nome: dados.nome };
      renderConta();
      el("#codigo-jogador").textContent = await obterCodigoProprio();
      renderListaAmigos();
      atualizarBotaoConta();
      await puxarProgressoDaConta();
      var dadosStats = await concluidosGuardados();
      var ids = Object.keys(dadosStats);
      enviarEstatisticasProprias(ids.length, ids.filter(function(k){ return dadosStats[k]===true; }).length, await calcularStreak());
    } catch(e){
      aviso.textContent = "Não consegui ligar ao servidor. Tenta outra vez.";
    }
  };
}
function atualizarBotaoConta(){
  el("#b-nav-conta").textContent = contaAtual ? contaAtual.nome : "Entrar";
}
async function abrirModalConta(){
  await carregarConta();
  renderConta();
  atualizarBotaoConta();
  el("#codigo-jogador").textContent = await obterCodigoProprio();
  el("#aviso-amigo").textContent = "";
  el("#cortina-conta").classList.add("aberta");
  el("#modal-conta").classList.add("aberta");
  // garante que o próprio jogador existe na BD, para os amigos o conseguirem adicionar
  var dados = await concluidosGuardados();
  var ids = Object.keys(dados);
  enviarEstatisticasProprias(ids.length, ids.filter(function(k){ return dados[k] === true; }).length, await calcularStreak());
  renderListaAmigos();
}
function fecharModalConta(){
  el("#cortina-conta").classList.remove("aberta");
  el("#modal-conta").classList.remove("aberta");
}
el("#b-nav-conta").onclick = abrirModalConta;
el("#b-fechar-conta").onclick = fecharModalConta;
el("#cortina-conta").onclick = fecharModalConta;
async function enviarEstatisticasProprias(total, semAjuda, streak){
  try {
    var codigo = await obterCodigoProprio();
    var nome = contaAtual ? contaAtual.nome : "Jogador";
    // um 403 (código de outro dispositivo) também fica em silêncio
    await escritaJogador(codigo, "/jogador/" + encodeURIComponent(codigo), "POST",
      { nome: nome, total: total, sem_ajuda: semAjuda, streak: streak });
  } catch(e){ /* falha silenciosa — não é crítico para a experiência */ }
}
/* A lista de amigos passou a viver no servidor e a ser simétrica: quem te
   adiciona aparece automaticamente na tua lista. O localStorage fica só
   como cache, para a tabela não ficar vazia se o servidor não responder. */
async function amigosEmCache(){
  var s = await loja.get(CHAVE_AMIGOS);
  if (!s) return [];
  try { var l = JSON.parse(s); return Array.isArray(l) ? l : []; } catch(e){ return []; }
}
async function guardarAmigos(lista){ await loja.set(CHAVE_AMIGOS, JSON.stringify(lista)); }

var CHAVE_AMIGOS_MIGRADOS = "tugle:amigos-migrados";
async function migrarAmigosLocais(codigo){
  // quem já tinha amigos guardados no browser antes desta mudança
  if (await loja.get(CHAVE_AMIGOS_MIGRADOS)) return true;
  var antigos = await amigosEmCache();
  for (var i=0;i<antigos.length;i++){
    try {
      var r = await escritaJogador(codigo, "/amizade", "POST", { codigo: codigo, amigo: antigos[i].codigo });
      // 404 = esse código já não existe; não vale a pena voltar a tentar
      if (!r.ok && r.status !== 404 && r.status !== 400) return false;
    } catch(e){ return false; } // sem rede: tenta outra vez para a próxima
  }
  await loja.set(CHAVE_AMIGOS_MIGRADOS, "1");
  return true;
}

async function obterAmigos(){
  var codigo = await obterCodigoProprio();
  var migrado = await migrarAmigosLocais(codigo);
  try {
    var r = await fetch(baseURL() + "/amizade/" + encodeURIComponent(codigo));
    if (!r.ok) throw new Error("estado " + r.status);
    var lista = await r.json();
    // só substitui a cache depois da migração estar feita, senão apagava
    // amigos antigos que ainda não chegaram ao servidor
    if (migrado) await guardarAmigos(lista);
    return lista;
  } catch(e){
    return await amigosEmCache(); // offline — mostra o que estava guardado
  }
}
async function removerAmigo(codigo){
  var meu = await obterCodigoProprio();
  try {
    await escritaJogador(meu, "/amizade", "DELETE", { codigo: meu, amigo: codigo });
  } catch(e){}
  await renderListaAmigos();
}
async function renderListaAmigos(){
  var caixa = el("#lista-amigos");
  var dados = await concluidosGuardados();
  var ids = Object.keys(dados);
  var meuTotal = ids.length;
  var meuSemAjuda = ids.filter(function(k){ return dados[k] === true; }).length;
  var meuStreak = await calcularStreak();
  var meuCodigo = await obterCodigoProprio();
  caixa.innerHTML = '<div class="aviso neutro">A carregar…</div>';
  var amigos = await obterAmigos();

  if (!amigos.length){
    caixa.innerHTML = '<div class="aviso neutro">Ainda não tens amigos na lista. Partilha o teu código ou adiciona alguém pelo código dele.</div>';
    return;
  }

  // o /amizade/{codigo} já devolve as estatísticas de cada um — não é preciso um pedido por amigo
  var linhas = [{ codigo: meuCodigo, apelido: "Tu", eu: true, total: meuTotal, sem_ajuda: meuSemAjuda, streak: meuStreak }];
  linhas = linhas.concat(amigos.map(function(a){
    return { codigo: a.codigo, apelido: a.nome || a.apelido || a.codigo,
      total: a.total || 0, sem_ajuda: a.sem_ajuda || 0, streak: a.streak || 0 };
  }));
  linhas.sort(function(a,b){
    if (a.eu) return -1; if (b.eu) return 1; // "Tu" fica sempre no topo
    return (b.total||0) - (a.total||0);
  });

  var html = '<div style="display:flex;font-size:10.5px;color:rgba(var(--tinta-rgb),.62);text-transform:uppercase;letter-spacing:.06em;padding:0 0 6px;border-bottom:1px solid var(--linha)">'
    + '<span style="flex:1">Nome</span><span style="width:34px;text-align:center">Res.</span>'
    + '<span style="width:34px;text-align:center">S/aj.</span><span style="width:34px;text-align:center">Seq.</span><span style="width:22px"></span></div>';
  linhas.forEach(function(l){
    if (l.erro){
      html += '<div style="display:flex;align-items:center;padding:8px 0;border-bottom:1px solid var(--linha);font-size:13px;color:rgba(var(--tinta-rgb),.62)">'
        + '<span style="flex:1">' + esc(l.apelido || l.codigo) + ' — código inválido</span>'
        + '<button data-remover="'+esc(l.codigo)+'" style="width:22px;border:0;background:none;color:rgba(var(--tinta-rgb),.62);cursor:pointer;font-size:15px">×</button></div>';
      return;
    }
    var estilo = l.eu ? "font-weight:700;color:var(--acento)" : "color:var(--carvao)";
    html += '<div style="display:flex;align-items:center;padding:8px 0;border-bottom:1px solid var(--linha);font-size:13.5px;'+estilo+'">'
      + '<span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(l.apelido || l.codigo) + '</span>'
      + '<span style="width:34px;text-align:center">' + esc(l.total) + '</span>'
      + '<span style="width:34px;text-align:center">' + esc(l.sem_ajuda) + '</span>'
      + '<span style="width:34px;text-align:center">' + esc(l.streak) + '</span>'
      + '<span style="width:22px;text-align:center">' + (l.eu ? '' : '<button data-remover="'+esc(l.codigo)+'" style="border:0;background:none;color:rgba(var(--tinta-rgb),.62);cursor:pointer;font-size:15px">×</button>') + '</span>'
      + '</div>';
  });
  caixa.innerHTML = html;
  caixa.querySelectorAll("[data-remover]").forEach(function(b){
    b.onclick = function(){ removerAmigo(b.dataset.remover); };
  });
}
async function mostrarEstatisticas(){
  await carregarConta();
  var dados = await concluidosGuardados();
  var ids = Object.keys(dados);
  var total = ids.length;
  var semAjuda = ids.filter(function(k){ return dados[k] === true; }).length;
  var taxa = total ? Math.round((semAjuda/total)*100) : 0;
  var seq = await calcularSequencia();
  var streak = seq.atual;

  var linhas = [];
  linhas.push('<div style="display:flex;gap:14px;text-align:center;margin-bottom:16px">');
  linhas.push('<div style="flex:1"><div style="font-size:28px;font-family:var(--serif);color:var(--carvao)">'+total+'</div><div style="font-size:12px">resolvido'+(total===1?'':'s')+'</div></div>');
  linhas.push('<div style="flex:1"><div style="font-size:28px;font-family:var(--serif);color:var(--acento)">'+taxa+'%</div><div style="font-size:12px">taxa de acerto</div></div>');
  linhas.push('<div style="flex:1"><div style="font-size:28px;font-family:var(--serif);color:var(--carvao)">'+streak+'</div><div style="font-size:12px">dia'+(streak===1?'':'s')+' seguido'+(streak===1?'':'s')+'</div></div>');
  linhas.push('<div style="flex:1"><div style="font-size:28px;font-family:var(--serif);color:var(--carvao)">'+seq.melhor+'</div><div style="font-size:12px">melhor sequência</div></div>');
  linhas.push('</div>');
  linhas.push('<p class="ajuda" style="margin:0">Taxa de acerto = puzzles resolvidos sem nenhuma ajuda, sobre o total resolvido.</p>');

  el("#conteudo-estatisticas").innerHTML = linhas.join("");
  el("#cortina-estatisticas").classList.add("aberta");
  el("#estatisticas").classList.add("aberta");
  enviarEstatisticasProprias(total, semAjuda, streak);
}
function fecharEstatisticas(){
  el("#cortina-estatisticas").classList.remove("aberta");
  el("#estatisticas").classList.remove("aberta");
}
el("#b-abrir-estatisticas").onclick = mostrarEstatisticas;
el("#b-tema-estatisticas").onclick = mostrarEstatisticas;
el("#b-fechar-estatisticas").onclick = fecharEstatisticas;
el("#cortina-estatisticas").onclick = fecharEstatisticas;
el("#b-copiar-codigo").onclick = async function(){
  var codigo = await obterCodigoProprio();
  if (navigator.clipboard) navigator.clipboard.writeText(codigo).then(function(){
    var b = el("#b-copiar-codigo"); var original = b.textContent;
    b.textContent = "Copiado!"; setTimeout(function(){ b.textContent = original; }, 1500);
  });
};
el("#b-adicionar-amigo").onclick = async function(){
  var aviso = el("#aviso-amigo");
  var codigoAmigo = (el("#input-codigo-amigo").value || "").trim().toUpperCase();
  aviso.style.color = "";
  if (!codigoAmigo){ aviso.textContent = "Escreve o código do teu amigo."; return; }
  var codigoProprio = await obterCodigoProprio();
  if (codigoAmigo === codigoProprio){ aviso.textContent = "Esse é o teu próprio código."; return; }
  var amigos = await obterAmigos();
  if (amigos.some(function(a){ return a.codigo === codigoAmigo; })){ aviso.textContent = "Já tens esse amigo na lista."; return; }
  aviso.textContent = "A verificar…";
  try {
    var r = await escritaJogador(codigoProprio, "/amizade", "POST", { codigo: codigoProprio, amigo: codigoAmigo });
    if (r.status === 404){ aviso.textContent = "Não encontrei nenhum jogador com esse código. Ele já abriu a conta dele pelo menos uma vez?"; return; }
    if (r.status === 403){
      var erro = null; try { erro = await r.json(); } catch(e){}
      aviso.textContent = (erro && erro.detail) || "Não tens permissão para alterar este código de jogador.";
      return;
    }
    if (!r.ok) throw new Error("estado " + r.status);
    el("#input-codigo-amigo").value = "";
    aviso.textContent = "";
    await renderListaAmigos();
  } catch(e){
    aviso.textContent = "Não consegui adicionar agora. Tenta outra vez.";
  }
};

/* ============ boas-vindas (primeira visita) ============ */
(async function(){
  var visto = await loja.get("tugle:visto");
  if (visto) return;
  el("#cortina-boas-vindas").classList.add("aberta");
  el("#boas-vindas").classList.add("aberta");
})();
el("#b-fechar-boas-vindas").onclick = async function(){
  el("#cortina-boas-vindas").classList.remove("aberta");
  el("#boas-vindas").classList.remove("aberta");
  await loja.set("tugle:visto", "1");
};
el("#cortina-boas-vindas").onclick = function(){ el("#b-fechar-boas-vindas").click(); };

/* ============ cabeçalho: data e sequência ============ */
(function(){
  var hoje = new Date();
  el("#fita-dia").textContent = hoje.toLocaleDateString("pt-PT", { day:"2-digit", month:"short" });
})();
async function mostrarSequenciaNoTopo(){
  var seq = await calcularSequencia();
  var antigo = el("#fita-streak"); if (antigo) antigo.remove();
  if (seq.atual < 1) return;
  var span = criar("span", "fita-streak" + (seq.emRisco ? " em-risco" : ""), "🔥 " + seq.atual);
  span.id = "fita-streak";
  span.title = seq.emRisco
    ? "Sequência de " + seq.atual + " dia" + (seq.atual===1?"":"s") + ". Joga o puzzle de hoje para não a perderes."
    : seq.atual + " dia" + (seq.atual===1?"":"s") + " seguido" + (seq.atual===1?"":"s");
  span.setAttribute("aria-label", span.title);
  el("#fita-dia").insertAdjacentElement("afterend", span);
}
mostrarSequenciaNoTopo();

/* ============ badge do arquivo: quantos dias por jogar ============ */
async function atualizarBadgeArquivo(){
  var badge = el("#badge-arquivo");
  try {
    var r = await fetch(baseURL() + "/puzzles");
    if (!r.ok) throw new Error("estado " + r.status);
    var itens = await r.json();
    var concluidos = await concluidosGuardados();
    var porJogar = itens.filter(function(item){ return !(item.data in concluidos); }).length;
    if (porJogar > 0){
      badge.textContent = porJogar > 99 ? "99+" : String(porJogar);
      badge.style.display = "inline-block";
    } else {
      badge.style.display = "none";
    }
  } catch(e){ badge.style.display = "none"; }
}
atualizarBadgeArquivo();

/* Um puzzle vindo de um link #p= é texto de outra pessoa: só aceita a
   forma esperada (strings e números), para não meter lixo no jogo. */
function puzzleLocalValido(d){
  function texto(x){ return x === undefined || x === null || typeof x === "string"; }
  function num(x){ return typeof x === "number" && isFinite(x) && x >= 0 && x < 100; }
  if (!d || typeof d !== "object" || !Array.isArray(d.entradas) || !d.grelha || !Array.isArray(d.grelha.colocadas)) return false;
  if (!num(d.grelha.linhas) || !num(d.grelha.colunas) || d.entradas.length > 60) return false;
  var okEntradas = d.entradas.every(function(e){
    return e && typeof e === "object" && texto(e.id) && texto(e.resposta) && texto(e.pista) && texto(e.titulo)
      && texto(e.artista) && texto(e.capa) && texto(e.audio);
  });
  var okGrelha = d.grelha.colocadas.every(function(w){
    return w && typeof w.palavra === "string" && /^[A-Z]{1,20}$/.test(w.palavra) && num(w.r) && num(w.c)
      && (w.dir === "across" || w.dir === "down") && typeof w.entradaId === "string";
  });
  return okEntradas && okGrelha && texto(d.nome);
}

/* ============ arranque ============ */
(async function(){
  mostrarEsqueleto();

  await carregarConta();
  atualizarBotaoConta();
  await puxarProgressoDaConta(); // antes de carregar o puzzle, para já vir preenchido
  migrarAmigosLocais(await obterCodigoProprio()); // envia amigos antigos do browser para o servidor

  var cfg = await loja.get(CHAVE_CFG);
  if (cfg){ try { config = JSON.parse(cfg); } catch(e){} }

  await iniciarVolume();

  var guardados = await loja.get(CHAVE);
  if (guardados){ try { puzzles = JSON.parse(guardados); } catch(e){ puzzles = []; } }
  var semExemplo = puzzles.filter(function(p){ return !(p.nome || "").startsWith("Estreia"); });
  var totalAntes = puzzles.length;
  puzzles = semExemplo;
  desduplicarPuzzles();
  if (puzzles.length !== totalAntes){ await guardar(); }

  var puzzleDoLinkPartilhado = null;
  if (location.hash.indexOf("#d=")===0){
    var dataPartilhada = location.hash.slice(3);
    try {
      var r = await fetch(baseURL() + "/puzzle/" + dataPartilhada);
      if (r.ok){ puzzleDoLinkPartilhado = await r.json(); }
    } catch(e){}
  } else if (location.pathname.indexOf("/jogar/modo/")===0){
    var partesModo = location.pathname.slice("/jogar/modo/".length).split("/");
    var origemModo = partesModo[0] || "todos", decadaModo = partesModo[1] || "todas";
    try {
      var rModo = await fetch(baseURL() + "/puzzle/hoje/modo/" + origemModo + "/" + decadaModo);
      if (rModo.ok){ puzzleDoLinkPartilhado = await rModo.json(); }
    } catch(e){}
  } else if (location.hash.indexOf("#p=")===0){
    try {
      var d = JSON.parse(deBase64(location.hash.slice(3)));
      if (puzzleLocalValido(d)){ d.id = String(d.id || id()); delete d.verificacao; puzzles.unshift(d); }
    } catch(e){}
  }

  var conseguiuHoje = await buscarPuzzleHoje(true);

  if (puzzleDoLinkPartilhado){
    var base = baseURL();
    puzzleDoLinkPartilhado.entradas.forEach(function(e){ if (e.audio && e.audio.indexOf("http")!==0) e.audio = base + e.audio; });
    var iPartilhado = puzzles.findIndex(function(x){ return x.id===puzzleDoLinkPartilhado.id; });
    if (iPartilhado>-1) puzzles[iPartilhado] = puzzleDoLinkPartilhado; else puzzles.unshift(puzzleDoLinkPartilhado);
    desduplicarPuzzles();
    await guardar();
    await carregar(puzzleDoLinkPartilhado);
  }

  if (!conseguiuHoje && !puzzleDoLinkPartilhado){
    if (!puzzles.length){ puzzles = [puzzleExemplo()]; await guardar(); }
    el("#sel-puzzle").value = puzzles[0].id;
    await carregar(puzzles[0]);
  }

  encherSelects();
  el("#sel-puzzle").value = atual.id;

  if (location.hash === "#sobre") irPara("sobre");
  else if (location.hash === "#contacto") irPara("contacto");
  else if (location.hash === "#conta") abrirModalConta();

  var ecraReload = el("#ecra-reload");
  ecraReload.classList.add("escondido");
  setTimeout(function(){ ecraReload.style.display = "none"; }, 350);
})();

})();
