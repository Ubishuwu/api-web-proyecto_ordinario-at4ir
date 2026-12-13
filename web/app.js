// Utilidades para interactuar con la API REST del backend. Se usa en app.js
const API = "/api";

async function api(path, opts) {
  const res = await fetch(API + path, opts);
  if (!res.ok) {
    let msg = res.status + " " + res.statusText;
    try { const j = await res.json(); if (j.detail) msg = j.detail; } catch (e) {}
    throw new Error(msg);
  }
  return res.json();
}

function postJSON(path, body) {
  return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

function escapar(s) {
  return String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

const PALETA = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac"];
const colorCat = {};
function colorDeCategoria(cat) {
  if (!(cat in colorCat)) colorCat[cat] = PALETA[Object.keys(colorCat).length % PALETA.length];
  return colorCat[cat];
}

// Consulta el estado de la API
(async () => {
  const el = document.getElementById("estado-api");
  try {
    const s = await api("/health");
    el.className = "estado ok";
    el.innerHTML = `<span class="punto"></span>API activa · ${s.noticias} noticias`;
  } catch (e) {
    el.className = "estado err";
    el.innerHTML = `<span class="punto"></span>API no disponible`;
  }
})();

// Buscador de noticias similares (por título y por contenido)
document.getElementById("q-buscar").addEventListener("click", async () => {
  const texto = document.getElementById("q-texto").value.trim();
  const n = parseInt(document.getElementById("q-n").value, 10) || 5;
  const metrica = document.getElementById("q-metrica").value;
  if (!texto) return;

  const rt = document.getElementById("res-titulo");
  const rc = document.getElementById("res-contenido");
  rt.innerHTML = rc.innerHTML = '<div class="text-muted small">Buscando…</div>';

  try {
    const [t, c] = await Promise.all([
      postJSON("/similares/titulo", { texto, n, metrica }),
      postJSON("/similares/contenido", { texto, n, metrica }),
    ]);
    renderResultados(rt, t.resultados);
    renderResultados(rc, c.resultados);
  } catch (e) {
    rt.innerHTML = rc.innerHTML = `<div class="alert alert-danger small">${escapar(e.message)}</div>`;
  }
});

function renderResultados(cont, resultados) {
  if (!resultados || !resultados.length) {
    cont.innerHTML = '<div class="text-muted small">Sin resultados.</div>';
    return;
  }
  cont.innerHTML = resultados.map(r => {
    const pct = (r.similitud * 100).toFixed(1);
    return `<article class="item">
      <div class="t">${escapar(r.titulo)}</div>
      <div class="c">${escapar(r.contenido)}</div>
      <div class="meta">
        <span class="chip"><span class="dot" style="background:${colorDeCategoria(r.categoria)}"></span>${escapar(r.categoria)}</span>
        <span>${escapar(r.fuente)}</span>
        <span>${escapar(r.fecha)}</span>
        <span class="sim ms-auto">
          <span class="track"><span class="fill" style="width:${pct}%"></span></span>
          <span class="val">${pct}%</span>
        </span>
      </div>
    </article>`;
  }).join("");
}

// Agrumamiento de noticias
document.getElementById("c-cargar").addEventListener("click", async () => {
  const algoritmo = document.getElementById("c-algoritmo").value;
  const detalle = document.getElementById("c-detalle");
  detalle.innerHTML = '<span class="text-muted">Cargando…</span>';
  try {
    const data = await api("/clustering/" + algoritmo);
    const nots = data.noticias;
    graficar("plot-cluster", nots, n => "Grupo " + n.grupo, "Grupos del algoritmo (" + algoritmo + ")");
    graficar("plot-categoria", nots, n => n.categoria, "Categorías originales");
    detalle.innerHTML = '<span class="text-muted">Selecciona un punto…</span>';
  } catch (e) {
    detalle.innerHTML = `<div class="alert alert-danger small">${escapar(e.message)}</div>`;
  }
});

// Botón "Alejar" que restablece el zoom para ver todos los puntos
document.getElementById("c-alejar").addEventListener("click", () => {
  ["plot-cluster", "plot-categoria"].forEach(id => {
    const div = document.getElementById(id);
    if (div && div.data) Plotly.relayout(div, { "xaxis.autorange": true, "yaxis.autorange": true });
  });
});

function graficar(divId, noticias, claveGrupo, titulo) {
  const grupos = {};
  noticias.forEach((n, i) => {
    const k = claveGrupo(n);
    (grupos[k] = grupos[k] || { x: [], y: [], text: [], cd: [] });
    grupos[k].x.push(n.x); grupos[k].y.push(n.y);
    grupos[k].text.push(n.titulo); grupos[k].cd.push(i);
  });
  const trazas = Object.keys(grupos).sort().map(k => ({
    x: grupos[k].x, y: grupos[k].y, customdata: grupos[k].cd, text: grupos[k].text,
    name: String(k), mode: "markers", type: "scattergl",
    marker: { size: 6, opacity: 0.8 },
    hovertemplate: "%{text}<extra>" + k + "</extra>",
  }));
  const layout = {
    title: { text: titulo, font: { family: "Fraunces, serif", size: 15 } },
    font: { family: "IBM Plex Sans, sans-serif", size: 11 },
    margin: { t: 42, r: 12, b: 28, l: 30 },
    legend: { font: { size: 10 } }, hovermode: "closest",
    paper_bgcolor: "#fff", plot_bgcolor: "#fff",
  };
  Plotly.newPlot(divId, trazas, layout, { responsive: true, displayModeBar: false, scrollZoom: true });
  document.getElementById(divId).on("plotly_click", ev => mostrarDetalle(noticias[ev.points[0].customdata]));
}

function mostrarDetalle(n) {
  document.getElementById("c-detalle").innerHTML = `
    <div class="t serif">${escapar(n.titulo)}</div>
    <div class="mt-2"><span class="chip"><span class="dot" style="background:${colorDeCategoria(n.categoria)}"></span>${escapar(n.categoria)}</span>
    <span class="text-muted ms-2">grupo ${n.grupo}</span></div>`;
}

// Red de noticias similares (por título)
const umbral = document.getElementById("g-umbral");
umbral.addEventListener("input", () => {
  document.getElementById("g-umbral-val").textContent = parseFloat(umbral.value).toFixed(2);
});

let cy = null;

function initCy() {
  cy = cytoscape({
    container: document.getElementById("cy"),
    style: [
      { selector: "node", style: {
          "background-color": "data(color)", "label": "data(label)",
          "font-family": "IBM Plex Sans, sans-serif", "font-size": "8px",
          "width": 22, "height": 22, "text-wrap": "ellipsis",
          "text-max-width": "90px", "color": "#333" } },
      { selector: "node.inicial", style: {
          "background-color": "#b1122b", "width": 32, "height": 32,
          "border-width": 3, "border-color": "#f0c9d0", "color": "#b1122b",
          "font-weight": "bold" } },
      { selector: "edge", style: {
          "width": "mapData(peso, 0, 1, 1, 9)", "line-color": "#c9cbc5",
          "curve-style": "bezier", "opacity": 0.7 } },
      { selector: ".sel", style: { "border-width": 3, "border-color": "#16181d" } },
    ],
    layout: { name: "cose", animate: false },
  });

  cy.on("tap", "node", async evt => {
    const nodo = evt.target;
    cy.elements().removeClass("sel");
    nodo.addClass("sel");
    mostrarDetalleGrafo(nodo.data());
    if (nodo.data("titulo")) await expandir(nodo);
  });
}

async function agregarVecinos(origenId, texto) {
  const n = parseInt(document.getElementById("g-n").value, 10) || 5;
  const umb = parseFloat(document.getElementById("g-umbral").value);
  const data = await postJSON("/similares/titulo", { texto, n, metrica: "coseno" });

  data.resultados.forEach(r => {
    if (r.similitud < umb || r.id === origenId) return;
    if (cy.getElementById(r.id).empty()) {
      cy.add({ group: "nodes", data: {
        id: r.id, label: r.titulo.slice(0, 40), titulo: r.titulo,
        contenido: r.contenido, fuente: r.fuente, fecha: r.fecha,
        categoria: r.categoria, color: colorDeCategoria(r.categoria) } });
    }
    const ejeId = [origenId, r.id].sort().join("__");
    if (cy.getElementById(ejeId).empty() && origenId !== r.id) {
      cy.add({ group: "edges", data: { id: ejeId, source: origenId, target: r.id, peso: r.similitud } });
    }
  });
  actualizarLeyenda();
  cy.layout({ name: "cose", animate: false }).run();
}

async function expandir(nodo) {
  try { await agregarVecinos(nodo.id(), nodo.data("titulo")); }
  catch (e) { console.error(e); }
}

document.getElementById("g-iniciar").addEventListener("click", async () => {
  const texto = document.getElementById("g-texto").value.trim();
  if (!texto) return;
  if (!cy) initCy();
  cy.elements().remove();
  cy.add({ group: "nodes", data: { id: "consulta", label: "consulta" }, classes: "inicial" });
  try {
    await agregarVecinos("consulta", texto);
  } catch (e) {
    document.getElementById("g-detalle").innerHTML = `<div class="alert alert-danger small">${escapar(e.message)}</div>`;
  }
});

function mostrarDetalleGrafo(d) {
  if (!d.titulo) return;
  document.getElementById("g-detalle").innerHTML = `
    <div class="t">${escapar(d.titulo)}</div>
    <div class="mt-2"><span class="chip"><span class="dot" style="background:${colorDeCategoria(d.categoria)}"></span>${escapar(d.categoria)}</span></div>
    <div class="c mt-2 text-muted" style="font-size:.85rem">${escapar(d.contenido || "")}</div>
    <div class="text-muted mt-2" style="font-size:.8rem">${escapar(d.fuente || "")} · ${escapar(d.fecha || "")}</div>`;
}

function actualizarLeyenda() {
  document.getElementById("g-leyenda").innerHTML =
    "<strong>Categorías:</strong> " + Object.keys(colorCat).map(c =>
      `<span class="g"><span class="color" style="background:${colorCat[c]}"></span>${escapar(c)}</span>`).join("");
}
