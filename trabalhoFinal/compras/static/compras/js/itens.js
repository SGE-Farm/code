// Linhas de itens das telas de compra e venda (formset do Django).
// Adiciona linhas a partir do <template>, remove marcando DELETE e recalcula
// subtotais e total. Na venda, preço e saldo vêm de #produtos-dados, e o
// desconto de cliente cadastrado (data-desconto) vale quando há cliente.
(function () {
  const tabela = document.querySelector("[data-formset]");
  if (!tabela) return;

  const prefixo = tabela.dataset.formset;
  const corpo = tabela.querySelector("tbody");
  const totalForms = document.getElementById(`id_${prefixo}-TOTAL_FORMS`);
  const modelo = document.getElementById(`${prefixo}-modelo`);
  const dados = document.getElementById("produtos-dados");
  const produtos = dados ? JSON.parse(dados.textContent) : {};
  const totalEl = document.getElementById("itens-total");
  const moeda = (valor) => valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

  function campo(linha, nome) {
    return linha.querySelector(`[name$="-${nome}"]`);
  }

  function escrever(linha, seletor, texto) {
    const el = linha.querySelector(seletor);
    if (el) el.textContent = texto;
    return el;
  }

  function atualizarLinha(linha) {
    const produto = produtos[campo(linha, "produto").value];
    const quantidade = parseInt(campo(linha, "quantidade").value, 10) || 0;
    const valorCampo = campo(linha, "valor_unitario");
    const unitario = valorCampo ? parseFloat(valorCampo.value) || 0 : produto ? produto.preco : 0;

    escrever(linha, ".js-preco", produto ? moeda(produto.preco) : "—");
    const saldo = escrever(linha, ".js-saldo", produto ? produto.saldo : "—");
    if (saldo) saldo.classList.toggle("text-danger", !!produto && quantidade > produto.saldo);

    linha.dataset.subtotal = quantidade * unitario;
    escrever(linha, ".js-subtotal", quantidade * unitario ? moeda(quantidade * unitario) : "—");
  }

  const percentualDesconto = parseFloat(tabela.dataset.desconto) || 0;
  const clienteEl = document.getElementById("id_cliente");
  const subtotalEl = document.getElementById("itens-subtotal");
  const descontoEl = document.getElementById("itens-desconto");

  function atualizarTotal() {
    let total = 0;
    corpo.querySelectorAll(".linha-item:not([hidden])").forEach((linha) => {
      total += parseFloat(linha.dataset.subtotal) || 0;
    });
    if (subtotalEl) subtotalEl.textContent = total ? moeda(total) : "—";
    if (descontoEl) {
      const comCliente = clienteEl && /^\d+$/.test(clienteEl.value);
      const desconto = comCliente ? Math.round(total * percentualDesconto) / 100 : 0;
      descontoEl.textContent = comCliente ? (desconto ? `− ${moeda(desconto)}` : "—") : "Consumidor final: sem desconto";
      total -= desconto;
    }
    if (totalEl) totalEl.textContent = total ? moeda(total) : "—";
  }

  if (clienteEl) clienteEl.addEventListener("change", atualizarTotal);

  corpo.addEventListener("input", (evento) => {
    const linha = evento.target.closest(".linha-item");
    if (linha) {
      atualizarLinha(linha);
      atualizarTotal();
    }
  });

  corpo.addEventListener("click", (evento) => {
    const botao = evento.target.closest(".js-remover");
    if (!botao) return;
    const linha = botao.closest(".linha-item");
    campo(linha, "DELETE").checked = true;
    linha.hidden = true;
    atualizarTotal();
  });

  document.querySelector(".js-adicionar").addEventListener("click", () => {
    const indice = parseInt(totalForms.value, 10);
    const html = modelo.innerHTML.replace(/__prefix__/g, indice);
    corpo.insertAdjacentHTML("beforeend", html);
    totalForms.value = indice + 1;
    corpo.lastElementChild.querySelector("select, input").focus();
  });

  corpo.querySelectorAll(".linha-item").forEach(atualizarLinha);
  atualizarTotal();
})();
