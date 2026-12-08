// Gráfico do dashboard: vendas (e compras, para o Admin) confirmadas por mês.
// Os dados vêm do backend (#grafico-dados); o estilo segue o gráfico do template.
document.addEventListener("DOMContentLoaded", function () {
  const elemento = document.getElementById("grafico-movimentacoes");
  const fonte = document.getElementById("grafico-dados");
  if (!elemento || !fonte || typeof ApexCharts === "undefined") return;

  const dados = JSON.parse(fonte.textContent);
  const moeda = (valor) => valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

  new ApexCharts(elemento, {
    // Sem permissão de compras, o backend não envia a série "compras".
    series: [{ name: "Vendas", data: dados.vendas }].concat(
      dados.compras ? [{ name: "Compras", data: dados.compras }] : []
    ),
    chart: {
      type: "bar",
      height: 260,
      toolbar: { show: false },
      zoom: { enabled: false },
      fontFamily: "Plus Jakarta Sans, sans-serif",
    },
    colors: ["#072F1F", "#B4F105"],
    states: { hover: { filter: { type: "none" } } },
    plotOptions: { bar: { horizontal: false, columnWidth: "48%", borderRadius: 0 } },
    dataLabels: { enabled: false },
    stroke: { show: true, width: 2, colors: ["transparent"] },
    legend: { show: false },
    grid: {
      borderColor: "#E9EFEF",
      strokeDashArray: 4,
      yaxis: { lines: { show: true } },
      xaxis: { lines: { show: false } },
    },
    xaxis: {
      categories: dados.rotulos,
      labels: { style: { colors: "#6C7E75", fontSize: "11px", fontWeight: 500 } },
      axisBorder: { show: false },
      axisTicks: { show: false },
    },
    yaxis: {
      labels: {
        style: { colors: "#6C7E75", fontSize: "11px" },
        formatter: (valor) => moeda(valor).replace(",00", ""),
      },
    },
    fill: { opacity: 1 },
    tooltip: { y: { formatter: moeda }, theme: "dark" },
  }).render();
});
