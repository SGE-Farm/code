// Cadastro rápido nos campos de seleção (ver core/cadastro_rapido.py).
// Acrescenta a opção "+ Cadastrar novo..." aos selects configurados em
// #atalhos-cadastro. Ao escolhê-la, guarda o que já foi preenchido no
// sessionStorage e abre a tela de cadastro com ?next=<esta tela>. Na volta
// (?novo=<pk>), restaura o formulário e seleciona o registro criado.
(function () {
  const config = document.getElementById("atalhos-cadastro");
  if (!config) return;

  const atalhos = JSON.parse(config.textContent);
  const VALOR_CADASTRAR = "__cadastrar__";
  const CHAVE = `cadastro-rapido:${location.pathname}`;
  const VALIDADE_MS = 30 * 60 * 1000;

  // "itens-0-produto" e "produto" usam o mesmo atalho.
  function atalhoDo(select) {
    return atalhos[select.name.replace(/^.*-/, "")];
  }

  function prepararSelects(raiz) {
    raiz.querySelectorAll("select").forEach((select) => {
      const atalho = atalhoDo(select);
      if (!atalho || select.querySelector(`option[value="${VALOR_CADASTRAR}"]`)) return;
      select.add(new Option(`+ ${atalho.rotulo}`, VALOR_CADASTRAR));
      select.dataset.anterior = select.value;
    });
  }

  function urlSemNovo() {
    const url = new URL(location.href);
    url.searchParams.delete("novo");
    return url;
  }

  function salvarEstado(form, campo) {
    const valores = [];
    for (const el of form.elements) {
      if (!el.name || el.name === "csrfmiddlewaretoken" || el.type === "submit") continue;
      valores.push([el.name, el.type === "checkbox" ? el.checked : el.value]);
    }
    sessionStorage.setItem(CHAVE, JSON.stringify({ campo, valores, quando: Date.now() }));
  }

  function restaurarEstado(novo) {
    const salvo = sessionStorage.getItem(CHAVE);
    sessionStorage.removeItem(CHAVE);
    if (!salvo) return;
    const { campo, valores, quando } = JSON.parse(salvo);
    if (Date.now() - quando > VALIDADE_MS) return;

    const alvo = document.querySelector(`[name="${campo}"]`);
    const form = alvo ? alvo.form : document.querySelector("form[method='post']");
    if (!form) return;

    // Recria as linhas de itens que existiam antes de sair da tela.
    const total = valores.find(([nome]) => nome.endsWith("-TOTAL_FORMS"));
    const botaoAdicionar = document.querySelector(".js-adicionar");
    if (total && botaoAdicionar) {
      const campoTotal = form.elements[total[0]];
      while (campoTotal && parseInt(campoTotal.value, 10) < parseInt(total[1], 10)) botaoAdicionar.click();
    }

    for (const [nome, valor] of valores) {
      const el = form.elements[nome];
      if (!el || nome.endsWith("_FORMS")) continue;
      if (el.type === "checkbox") {
        el.checked = valor;
        const linha = el.closest(".linha-item");
        if (valor && linha && nome.endsWith("-DELETE")) linha.hidden = true;
      } else {
        el.value = valor === VALOR_CADASTRAR ? "" : valor;
      }
    }

    const campoNovo = form.elements[campo];
    if (campoNovo && novo && [...campoNovo.options].some((opcao) => opcao.value === novo)) {
      campoNovo.value = novo;
    }
    form.querySelectorAll("input, select").forEach((el) => {
      el.dataset.anterior = el.value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    });
    if (campoNovo) campoNovo.focus();
  }

  document.addEventListener("change", (evento) => {
    const select = evento.target;
    if (!(select instanceof HTMLSelectElement)) return;
    if (select.value !== VALOR_CADASTRAR) {
      select.dataset.anterior = select.value;
      return;
    }
    const atalho = atalhoDo(select);
    select.value = select.dataset.anterior || "";
    salvarEstado(select.form, select.name);
    const retorno = urlSemNovo();
    location.href = `${atalho.url}?next=${encodeURIComponent(retorno.pathname + retorno.search)}`;
  });

  // Linhas de itens adicionadas depois do carregamento também recebem a opção.
  new MutationObserver(() => prepararSelects(document)).observe(document.body, {
    childList: true,
    subtree: true,
  });

  prepararSelects(document);
  const novo = new URLSearchParams(location.search).get("novo");
  if (novo) history.replaceState(null, "", urlSemNovo());
  restaurarEstado(novo);
})();
