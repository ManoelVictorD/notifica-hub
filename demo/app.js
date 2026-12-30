/* notifica-hub — demonstração estática.
   Tudo é simulado no navegador com demo-data.json; nada é enviado de verdade.
   Sem dependências externas, sem rastreamento, sem dados pessoais reais. */
(function () {
  "use strict";

  var estado = null;

  function el(id) { return document.getElementById(id); }

  function texto(tag, conteudo) {
    var n = document.createElement(tag);
    n.textContent = conteudo;
    return n;
  }

  function mascara(destinatario) {
    if (!destinatario) { return "***"; }
    var at = destinatario.indexOf("@");
    if (at > 0) { return "***@" + destinatario.slice(at + 1); }
    if (destinatario.length <= 4) { return "***"; }
    return "***" + destinatario.slice(-4);
  }

  function rotuloStatus(status) {
    var mapa = { sent: "enviado", queued: "na fila", retry: "retentativa", dead: "DLQ", sending: "enviando" };
    return mapa[status] || status;
  }

  function renderFila() {
    var corpo = el("tabela-fila");
    corpo.textContent = "";
    estado.fila.forEach(function (item) {
      var tr = document.createElement("tr");
      tr.appendChild(texto("td", item.canal));
      tr.appendChild(texto("td", mascara(item.destinatario)));
      tr.appendChild(texto("td", item.modelo || "-"));
      var tdStatus = document.createElement("td");
      var pill = document.createElement("span");
      pill.className = "pill " + item.status;
      pill.textContent = rotuloStatus(item.status);
      tdStatus.appendChild(pill);
      tr.appendChild(tdStatus);
      tr.appendChild(texto("td", String(item.tentativas)));
      tr.appendChild(texto("td", item.ultimo_erro || "-"));
      corpo.appendChild(tr);
    });
  }

  function renderAuditoria() {
    var corpo = el("tabela-auditoria");
    corpo.textContent = "";
    estado.auditoria.entradas.forEach(function (item) {
      var tr = document.createElement("tr");
      tr.appendChild(texto("td", String(item.id)));
      tr.appendChild(texto("td", item.acao));
      tr.appendChild(texto("td", item.mensagem_id ? item.mensagem_id.slice(0, 8) + "…" : "-"));
      tr.appendChild(texto("td", mascara(item.destinatario)));
      tr.appendChild(texto("td", item.hash.slice(0, 12) + "…"));
      corpo.appendChild(tr);
    });
    var status = el("cadeia-status");
    status.textContent = estado.auditoria.integra
      ? "Cadeia íntegra, " + estado.auditoria.entradas.length + " entradas verificadas."
      : "Cadeia QUEBRADA, adulteração detectada.";
    status.className = "resultado " + (estado.auditoria.integra ? "ok" : "erro");
  }

  function renderEstatisticas() {
    var stats = estado.estatisticas;
    var kpis = el("kpis");
    kpis.textContent = "";
    [
      ["Total", stats.total],
      ["Enviados", stats.por_status.sent],
      ["Na fila", stats.por_status.queued],
      ["Retentativas", stats.por_status.retry],
      ["DLQ", stats.por_status.dead],
    ].forEach(function (par) {
      var div = document.createElement("div");
      div.className = "kpi";
      div.appendChild(texto("b", String(par[1])));
      div.appendChild(texto("span", par[0]));
      kpis.appendChild(div);
    });

    function barras(id, dados, classe) {
      var alvo = el(id);
      alvo.textContent = "";
      var maximo = Math.max.apply(null, Object.keys(dados).map(function (k) { return dados[k]; }));
      Object.keys(dados).forEach(function (chave) {
        var linha = document.createElement("div");
        linha.className = "barra-linha";
        linha.appendChild(texto("span", chave));
        var barra = document.createElement("div");
        barra.className = "barra";
        var preenchimento = document.createElement("i");
        preenchimento.className = classe(chave);
        preenchimento.style.width = (maximo ? (dados[chave] / maximo) * 100 : 0) + "%";
        barra.appendChild(preenchimento);
        linha.appendChild(barra);
        linha.appendChild(texto("span", String(dados[chave])));
        alvo.appendChild(linha);
      });
    }

    barras("barras-status", stats.por_status, function (chave) {
      return chave === "sent" ? "verde" : (chave === "dead" ? "vermelho" : (chave === "retry" ? "laranja" : ""));
    });
    barras("barras-canal", stats.por_canal, function () { return ""; });
  }

  function renderTudo() {
    renderFila();
    renderAuditoria();
    renderEstatisticas();
  }

  function trocarAba(nome) {
    var titulos = { enviar: "Enviar", fila: "Fila e DLQ", auditoria: "Auditoria", estatisticas: "Estatísticas", canais: "Canais" };
    document.title = (titulos[nome] || "Enviar") + ": notifica-hub, uma API, todos os canais";
    var botoes = document.querySelectorAll(".aba");
    botoes.forEach(function (b) {
      b.classList.toggle("ativa", b.getAttribute("data-aba") === nome);
    });
    var paineis = document.querySelectorAll(".painel");
    paineis.forEach(function (p) {
      p.classList.toggle("oculto", p.getAttribute("data-painel") !== nome);
    });
  }

  function validarDestinatario(canal, para) {
    if (canal === "email") { return /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(para); }
    if (canal === "whatsapp") { return /^\+[1-9]\d{7,14}$/.test(para); }
    if (canal === "telegram") { return /^(-?\d{6,20}|@[A-Za-z0-9_]{5,32})$/.test(para); }
    return false;
  }

  function init() {
    var botoes = document.querySelectorAll(".aba");
    botoes.forEach(function (b) {
      b.addEventListener("click", function () { trocarAba(b.getAttribute("data-aba")); });
    });

    var form = el("form-enviar");
    form.addEventListener("submit", function (evento) {
      evento.preventDefault();
      var canal = el("campo-canal").value;
      var para = el("campo-para").value.trim();
      var modelo = el("campo-modelo").value;
      var corpo = el("campo-corpo").value.trim();
      var resultado = el("resultado-envio");
      if (!validarDestinatario(canal, para)) {
        resultado.textContent = "Destinatário inválido para o canal " + canal + ".";
        resultado.className = "resultado erro";
        return;
      }
      if (!corpo) {
        resultado.textContent = "Escreva a mensagem antes de enfileirar.";
        resultado.className = "resultado erro";
        return;
      }
      estado.fila.unshift({
        canal: canal,
        destinatario: para,
        modelo: modelo || null,
        status: "queued",
        tentativas: 0,
        ultimo_erro: null,
      });
      estado.estatisticas.total += 1;
      estado.estatisticas.por_status.queued += 1;
      estado.estatisticas.por_canal[canal] += 1;
      renderFila();
      renderEstatisticas();
      resultado.textContent = "Enfileirado (simulação): a mensagem entrou na fila do canal " + canal + " e seria entregue pelo worker.";
      resultado.className = "resultado ok";
    });

    fetch("demo-data.json")
      .then(function (resposta) { return resposta.json(); })
      .then(function (dados) {
        estado = dados;
        renderTudo();
        document.getElementById("estado-carregando")?.remove();
      })
      .catch(function () {
        document.getElementById("estado-carregando")?.remove();
        var resultado = document.getElementById("resultado-envio");
        if (resultado) {
          resultado.textContent = "Erro ao carregar os dados de exemplo. Recarregue a página para tentar de novo.";
          resultado.className = "resultado erro";
        }
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
