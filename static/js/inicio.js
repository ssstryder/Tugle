
  var letras = "ABCJKLMNOPQRSTUVWXYZ";
  var grelha = document.getElementById("grelha-fundo");
  var padrao = [
    0,1,1,0,0,1,
    1,1,0,1,1,1,
    1,0,0,1,0,0,
    1,1,1,1,0,1,
    0,0,1,0,1,1,
    1,1,1,0,1,0,
    0,1,0,1,1,0
  ];
  padrao.forEach(function(cheia){
    var d = document.createElement("div");
    if (cheia){
      d.textContent = letras[Math.floor(Math.random()*letras.length)];
      d.style.animationDelay = (Math.random()*6) + "s";
    } else {
      d.className = "vazia";
    }
    grelha.appendChild(d);
  });

/* Sequência e contagem: lê os puzzles concluídos guardados pelo jogo. */
(function(){
  if (!window.TugleComum) return;
  var concluidos = {};
  try { concluidos = JSON.parse(localStorage.getItem("tugle:concluidos") || "{}") || {}; } catch(e){}
  if (Array.isArray(concluidos)){ var o = {}; concluidos.forEach(function(id){ o[id] = null; }); concluidos = o; }
  var seq = TugleComum.sequencia(concluidos);
  var caixa = document.getElementById("estado-dia");
  var fogo = document.getElementById("estado-streak");
  var texto = document.getElementById("estado-texto");
  if (!caixa) return;
  if (seq.atual > 0){
    fogo.textContent = "🔥 " + seq.atual + " dia" + (seq.atual === 1 ? "" : "s");
    if (seq.emRisco) fogo.classList.add("em-risco");
  }
  if (seq.feitoHoje){
    TugleComum.contagemAoVivo(texto, "Feito hoje ✓ · Próximo em ");
  } else if (seq.emRisco){
    texto.textContent = "Joga hoje para não perderes a sequência.";
  } else {
    return; // primeira visita ou sequência perdida: não mostra nada
  }
  caixa.hidden = false;
})();
