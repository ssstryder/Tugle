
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
