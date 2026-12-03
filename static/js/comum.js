/* Tugle — funções partilhadas pelas páginas (início e jogo).
   Script clássico: tudo fica global em window.TugleComum. */
(function(){
  var PRIMEIRO_DIA = "2026-08-20"; // dia do primeiro puzzle: é o Tugle #1

  /* Data de hoje em Lisboa (AAAA-MM-DD). O puzzle muda à meia-noite de
     Lisboa, por isso a sequência e a contagem usam este relógio, não o do
     fuso do dispositivo. */
  function hojeLisboa(agora){
    var partes = new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Lisbon", year: "numeric", month: "2-digit", day: "2-digit"
    }).formatToParts(agora || new Date());
    var p = {};
    partes.forEach(function(x){ p[x.type] = x.value; });
    return p.year + "-" + p.month + "-" + p.day;
  }

  function somarDias(iso, n){
    var d = new Date(iso + "T12:00:00Z");
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
  }

  /* Número do puzzle diário (Tugle #N), ou null para puzzles de modos. */
  function numeroPuzzle(id){
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(id))) return null;
    var dias = Math.round((Date.parse(id + "T12:00:00Z") - Date.parse(PRIMEIRO_DIA + "T12:00:00Z")) / 86400000);
    return dias >= 0 ? dias + 1 : null;
  }

  /* Sequência a partir do objeto de puzzles concluídos ({ "AAAA-MM-DD": semAjuda, ... }).
     - atual: dias seguidos até hoje (se hoje ainda não está feito, conta até ontem)
     - feitoHoje: o puzzle de hoje já está concluído
     - emRisco: há sequência mas hoje ainda não jogou
     - melhor: a maior sequência de sempre */
  function sequencia(concluidos, agora){
    var datas = {};
    Object.keys(concluidos || {}).forEach(function(id){
      if (/^\d{4}-\d{2}-\d{2}$/.test(id)) datas[id] = true;
    });
    var hoje = hojeLisboa(agora);
    var feitoHoje = !!datas[hoje];
    var cursor = feitoHoje ? hoje : somarDias(hoje, -1);
    var atual = 0;
    while (datas[cursor]){ atual++; cursor = somarDias(cursor, -1); }

    var ordenadas = Object.keys(datas).sort(), melhor = 0, corrida = 0, anterior = null;
    ordenadas.forEach(function(d){
      corrida = (anterior && somarDias(anterior, 1) === d) ? corrida + 1 : 1;
      if (corrida > melhor) melhor = corrida;
      anterior = d;
    });
    return { atual: atual, feitoHoje: feitoHoje, emRisco: atual > 0 && !feitoHoje, melhor: Math.max(melhor, atual) };
  }

  /* Tempo até à próxima meia-noite de Lisboa, em segundos. */
  function segundosAteProximo(agora){
    var partes = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Europe/Lisbon", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23"
    }).formatToParts(agora || new Date());
    var p = {};
    partes.forEach(function(x){ p[x.type] = parseInt(x.value, 10); });
    return 86400 - (p.hour * 3600 + p.minute * 60 + p.second);
  }

  function formatarContagem(seg){
    var h = Math.floor(seg / 3600), m = Math.floor((seg % 3600) / 60);
    if (h > 0) return h + "h " + String(m).padStart(2, "0") + "m";
    return Math.max(1, m) + " min";
  }

  /* Liga um elemento a uma contagem que se atualiza sozinha. */
  function contagemAoVivo(elemento, prefixo){
    if (!elemento) return;
    function tique(){ elemento.textContent = prefixo + formatarContagem(segundosAteProximo()); }
    tique();
    return setInterval(tique, 30000);
  }

  window.TugleComum = {
    PRIMEIRO_DIA: PRIMEIRO_DIA,
    hojeLisboa: hojeLisboa,
    numeroPuzzle: numeroPuzzle,
    sequencia: sequencia,
    segundosAteProximo: segundosAteProximo,
    formatarContagem: formatarContagem,
    contagemAoVivo: contagemAoVivo
  };
})();
