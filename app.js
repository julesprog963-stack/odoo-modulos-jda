(function () {
  "use strict";

  const DATA = window.ODOO_DOCS_CATALOG;
  if (!DATA) {
    document.getElementById("app-main").innerHTML =
      '<div class="catalog-shell"><div class="empty-state"><h3>No se encontró el catálogo</h3><p>Ejecuta <code>python3 scripts/build_catalog.py</code> para generar <code>data/modules.js</code>.</p></div></div>';
    return;
  }

  const CATEGORIES = DATA.categories;
  const MODULES = DATA.modules;
  const CAT_MAP = new Map(CATEGORIES.map((c) => [c.id, c]));
  const MOD_MAP = new Map(MODULES.map((m) => [m.slug, m]));

  const state = {
    query: "",
    category: "all",
    onlyFeatured: false,
    onlyTests: false,
    onlyJs: false,
    sidebarFilter: "",
    paletteIndex: 0,
    paletteResults: [],
  };

  let scrollSpyObserver = null;
  const narrowFlow = matchMedia("(max-width: 650px)");

  const ICONS = {
    rrhh: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 11a3 3 0 1 0 0-6M19 20a5 5 0 0 0-2.5-4.3"/></svg>',
    pos: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M7 20h10M12 16v4M7 9h6M7 12h4"/></svg>',
    inventario: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg>',
    ventas: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h5"/></svg>',
    iot: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9V4h12v5"/><rect x="4" y="9" width="16" height="8" rx="2"/><path d="M8 17h8v3H8zM16 12h.01"/></svg>',
    web: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>',
    search: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
    check: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M8.5 12.5l2.3 2.3L16 9.5"/></svg>',
    alert: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3L2 20h20L12 3z"/><path d="M12 10v4M12 17h.01"/></svg>',
    chev: '<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>',
    copy: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
    copied: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 13l4 4L19 7"/></svg>',
    share: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>',
  };

  const SHARE_BASE = "https://julesprog963-stack.github.io/odoo-modulos-jda";

  function setMetaDescription(text) {
    const meta = document.querySelector('meta[name="description"]');
    if (meta && text) meta.setAttribute("content", text);
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function norm(str) {
    return String(str || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");
  }

  function linkFor(mod, query) {
    const path = "#/modulo/" + encodeURIComponent(mod.slug);
    const version = query.match(/\b(17|18|19)\b/)?.[1];
    return mod.ports?.[version] ? path + "/" + version : path;
  }

  function moduleMatches(mod, rawQuery) {
    const q = norm(rawQuery.trim());
    if (!q) return true;
    const haystack = [
      mod.title,
      mod.slug,
      mod.tagline, mod.version,
      ...Object.values(mod.ports || {}).map(port => "Odoo " + port.version),
      CAT_MAP.get(mod.category)?.name || "",
      ...(mod.depends || []),
      ...(mod.models_ext || []),
      ...(mod.models_new || []).map((m) => m.name + " " + m.description),
    ]
      .join(" ")
      .toLowerCase();
    const index = norm(haystack);
    return index.includes(q) || (mod.ports && q.split(/\s+/).every(word => index.includes(word)));
  }

  function getFilteredModules() {
    return MODULES.filter((m) => {
      if (state.category !== "all" && m.category !== state.category) return false;
      if (state.onlyFeatured && !m.featured) return false;
      if (state.onlyTests && (!m.test_files || m.test_files.length === 0)) return false;
      if (state.onlyJs && (!m.js_files || m.js_files.length === 0)) return false;
      if (!moduleMatches(m, state.query)) return false;
      return true;
    });
  }

  function hasActiveFilter() {
    return (
      Boolean(state.query.trim()) ||
      state.category !== "all" ||
      state.onlyFeatured ||
      state.onlyTests ||
      state.onlyJs
    );
  }

  const symbols = {
    hr_pago_horas: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 11h2m4 0h2m-8 3h2m4 0h2m-8 3h2m4 0h2"/>',
    hr_zk_adms: '<path d="M3 10a9 9 0 0 1 17-3M3 14v-1m18-2c0 3-.3 6-1 7M6 18c1-3-1-7 2-10a6 6 0 0 1 10 4q0 5-2 9M9 20c1-3 0-6 0-8a3 3 0 0 1 6 0q0 6-2 10M12 12v4"/>',
    pos_abonos_cuenta_cliente: '<path d="M4 7l13-4v4M20 11V9a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-2"/><path d="M21 11h-5a2.5 2.5 0 0 0 0 5h5z"/>',
    pos_encargos: '<path d="M4 8h16l1 13H3zM8 10V7a4 4 0 0 1 8 0v3"/>',
    community_iot_box: '<rect x="5" y="5" width="14" height="14" rx="3"/><path d="M9 2v3m6-3v3m0 14v3m-6-3v3M2 9h3m-3 6h3m14 0h3m-3-6h3M9 9h6v6H9z"/>'
  };

  function renderCard(mod, featuredVariant) {
    const tags = mod.ports || bridgeGuides[mod.slug] ? ['<span class="tag tag-accent">Manual visual</span>'] : [];
    if (mod.js_files.length > 0) {
      tags.push('<span class="tag tag-teal">OWL / JS</span>');
    }
    if (mod.test_files.length > 0) {
      tags.push(`<span class="tag">${mod.test_methods || mod.test_files.length} pruebas</span>`);
    } else if (mod.models_new.length > 0) {
      tags.push(`<span class="tag">${mod.models_new.length} modelos</span>`);
    }
    const maxTags = tags.slice(0, 3).join("");
    const icon = symbols[mod.slug]
      ? `<svg viewBox="0 0 24 24" aria-hidden="true">${symbols[mod.slug]}</svg>`
      : ICONS[mod.category] || ICONS.pos;

    return `
      <a class="module-card${featuredVariant ? " is-featured" : ""}" data-family="${esc(mod.category)}" href="${linkFor(mod, state.query)}">
        ${featuredVariant ? `<div class="district" aria-hidden="true"><canvas data-district="${esc(mod.slug)}"></canvas></div>` : ""}
        <div class="card-head">
          <span class="cat-icon" data-cat="${esc(mod.category)}">${icon}</span>
          <span class="card-category">${esc(CAT_MAP.get(mod.category)?.name)}</span>
          <svg class="go" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 19 19 5M6 5h13v13"/></svg>
        </div>
        <h3 class="card-title">${esc(mod.title)}</h3>
        <p class="card-tagline">${esc(mod.tagline)}</p>
        <div class="card-tags"><span class="card-version">${mod.ports ? "Odoo 17 · 18 · 19" : "v" + esc(mod.version)}</span>${maxTags}</div>
        ${featuredVariant ? "" : `<span class="card-slug">${esc(mod.slug)}</span>`}
      </a>
    `;
  }

  let stopScene;
  function startScene(district) {
    stopScene?.();
    stopScene = skyline(document.querySelector(".city"), district);
  }
  function renderCatalog() {
    cleanupScrollSpy();
    document.title = "Documentación Odoo · JDA Solutions";
    setMetaDescription(
      `Catálogo y documentación técnica interactiva de ${MODULES.length} módulos gratuitos (LGPL-3) para Odoo 17 Community desarrollados por JDA Solutions.`
    );
    setMobileMenuVisible(false);
    updateTopNav("catalog");

    const catCounts = new Map([["all", MODULES.length]]);
    CATEGORIES.forEach((c) => {
      catCounts.set(c.id, MODULES.filter((m) => m.category === c.id).length);
    });

    const pillsHtml = [
      `<button type="button" class="pill-btn${state.category === "all" ? " is-active" : ""}" data-cat-filter="all">Todos <span class="pill-count">${catCounts.get("all")}</span></button>`,
      ...CATEGORIES.map(
        (c) =>
          `<button type="button" class="pill-btn${state.category === c.id ? " is-active" : ""}" data-cat-filter="${esc(c.id)}">${esc(c.name)} <span class="pill-count">${catCounts.get(c.id)}</span></button>`
      ),
    ].join("");

    const main = document.getElementById("app-main");
    main.innerHTML = `
      <div class="catalog-shell">
        <header class="catalog-header">
          <canvas class="city" aria-hidden="true"></canvas>
          <h1>JDS SOLUTIONS <span>Módulos</span></h1>
          <p class="catalog-lead">Manuales de ${MODULES.length} módulos para Odoo Community. Explora sus vistas y sigue la configuración paso a paso.</p>
          <div class="catalog-search-box">
            ${ICONS.search}
            <input id="catalog-search" class="catalog-search-input" type="search" placeholder="Buscar módulos o modelos…" value="${esc(state.query)}" aria-label="Filtrar catálogo de módulos" />
          </div>
          <nav class="visual-links" aria-label="Manuales visuales de IoT">
            <span>Manuales visuales</span>
            <a href="#/modulo/community_iot_box/17">IoT Box</a>
            <a href="#/modulo/pos_community_iot">POS</a>
            <a href="#/modulo/sale_community_iot_bridge">Ventas</a>
          </nav>
        </header>
        <section class="catalog-toolbar" aria-label="Filtros del catálogo">
          <div class="category-pills" role="group" aria-label="Categorías de módulos">${pillsHtml}</div>
          <select id="category-mobile" aria-label="Categoría del módulo">
            <option value="all">Todos los módulos (${MODULES.length})</option>
            ${CATEGORIES.map(c => `<option value="${esc(c.id)}">${esc(c.name)} (${catCounts.get(c.id)})</option>`).join("")}
          </select>
          <details class="extra">
            <summary><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="17" r="2"/></svg>Filtros<span id="active-count"></span></summary>
            <div class="toolbar-toggles">
              <label class="toggle-check">
                <input type="checkbox" id="flt-featured" ${state.onlyFeatured ? "checked" : ""} />
                Solo destacados
              </label>
              <label class="toggle-check">
                <input type="checkbox" id="flt-tests" ${state.onlyTests ? "checked" : ""} />
                Con pruebas
              </label>
              <label class="toggle-check">
                <input type="checkbox" id="flt-js" ${state.onlyJs ? "checked" : ""} />
                Con OWL / JS
              </label>
            </div>
          </details>
        </section>
        <div id="matches"></div>
      </div>`;

    startScene(0);
    const categorySelect = main.querySelector("#category-mobile");
    categorySelect.onchange = () => {
      state.category = categorySelect.value;
      refresh();
    };
    function refresh() {
      categorySelect.value = state.category;
      const filtered = getFilteredModules();
      const showFeaturedBand = !hasActiveFilter();
      const featured = MODULES.filter(m => m.featured).sort((a,b)=>Number(!!b.ports)-Number(!!a.ports));
      const count = [state.onlyFeatured, state.onlyTests, state.onlyJs].filter(Boolean).length;
      document.getElementById("active-count").textContent = count || "";
      main.querySelectorAll("[data-cat-filter]").forEach(btn => {
        const selected = btn.dataset.catFilter === state.category;
        btn.classList.toggle("is-active", selected);
        btn.setAttribute("aria-pressed", selected);
      });
      document.getElementById("matches").innerHTML = `
        ${
          showFeaturedBand
            ? `<section class="catalog-section" aria-labelledby="heading-featured">
                <div class="section-heading-row">
                  <h2 id="heading-featured">Módulos destacados</h2>
                  <div class="arrows">
                    <span class="rail-position" aria-hidden="true"></span>
                    <button class="icon-btn" aria-label="Destacados anteriores">${ICONS.chev}</button>
                    <button class="icon-btn" aria-label="Destacados siguientes">${ICONS.chev}</button>
                  </div>
                </div>
                <div class="module-grid showcase">
                  ${featured.map((m) => renderCard(m, true)).join("")}
                </div>
              </section>`
            : ""
        }

        <section class="catalog-section" aria-labelledby="heading-all">
          <div class="section-heading-row">
            <h2 id="heading-all">${state.category === "all" ? "Catálogo completo" : esc(CAT_MAP.get(state.category)?.name || "Resultados")}</h2>
            <span class="section-count" role="status">${filtered.length} de ${MODULES.length} módulos</span>
          </div>
          ${
            filtered.length > 0
              ? `<div class="module-grid">${filtered.map((m) => renderCard(m, false)).join("")}</div>`
              : `<div class="empty-state">
                  ${ICONS.search}
                  <h3>Sin módulos coincidentes</h3>
                  <p>No encontramos resultados para la búsqueda o filtros activos.</p>
                  <button type="button" class="btn btn-primary" id="clear-filters-btn">Limpiar filtros</button>
                </div>`
          }
        </section>
      `;
      const rail = main.querySelector(".showcase");
      if (rail) {
        rail.querySelectorAll("canvas").forEach(paintDistrict);
        const motion = matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)");
        rail.onpointermove = event => {
          const card = event.target.closest(".module-card");
          if (!card || !motion.matches) return;
          const rect = card.getBoundingClientRect();
          card.style.setProperty("--spot", ((event.clientX - rect.left) / rect.width * 100) + "%");
        };
        const [prev, next] = main.querySelectorAll(".arrows button");
        const update = () => {
          const stride = rail.children[1].offsetLeft - rail.children[0].offsetLeft;
          const first = Math.round(rail.scrollLeft / stride) + 1;
          const last = Math.min(rail.childElementCount, first - 1 + Math.round(rail.clientWidth / stride));
          rail.parentElement.querySelector(".rail-position").textContent = (last===first?first:first+"–"+last) + " / " + rail.childElementCount;
          prev.disabled = rail.scrollLeft < 2;
          next.disabled = rail.scrollWidth - rail.scrollLeft <= rail.clientWidth + 2;
        };
        const step = dir => {
          const stride = rail.children[0].getBoundingClientRect().width + parseFloat(getComputedStyle(rail).gap);
          rail.scrollBy({ left: dir * stride });
        };
        prev.onclick = () => step(-1);
        next.onclick = () => step(1);
        rail.onscroll = update;
        new ResizeObserver(update).observe(rail);
        update();
      }
      main.querySelector("#clear-filters-btn")?.addEventListener("click", () => {
        Object.assign(state, {query:"",category:"all",onlyFeatured:false,onlyTests:false,onlyJs:false});
        renderCatalog();
        document.getElementById("catalog-search").focus();
      });
    }
    refresh();
    const extra = main.querySelector(".extra");
    main.querySelector(".catalog-shell").onclick = e => {
      if (!extra.contains(e.target)) extra.open = false;
    };
    extra.onkeydown = e => {
      if (e.key === "Escape") {
        extra.open = false;
        extra.querySelector("summary").focus();
      }
    };
    extra.addEventListener("focusout", e => {
      if (e.relatedTarget && !extra.contains(e.relatedTarget)) extra.open = false;
    });
    const search = document.getElementById("catalog-search");
    search.oninput = e => {
      state.query = e.target.value;
      refresh();
    };
    main.querySelectorAll("[data-cat-filter]").forEach(btn => {
      btn.onclick = () => {
        state.category = btn.dataset.catFilter;
        refresh();
      };
    });
    for (const [id,key] of Object.entries({"flt-featured":"onlyFeatured","flt-tests":"onlyTests","flt-js":"onlyJs"})) {
      document.getElementById(id).onchange = e => {
        state[key] = e.target.checked;
        refresh();
      };
    }
  }

  function renderArchitectureSvg(arch) {
    if (!arch || !Array.isArray(arch.nodes) || arch.nodes.length === 0) {
      return "";
    }
    const vertical = narrowFlow.matches && new Set(arch.nodes.map(n=>n.row)).size===1;
    if(vertical) arch={...arch,nodes:arch.nodes.map(n=>({...n,row:n.col,col:0}))};
    const maxCol = Math.max(...arch.nodes.map((n) => n.col || 0));
    const minRow = Math.min(...arch.nodes.map(n=>n.row||0));
    const maxRow = Math.max(...arch.nodes.map(n=>n.row||0))-minRow;
    const nodeW = 192;
    const nodeH = vertical && arch.nodes.every(n=>n.label.length<=21 && (n.sub||"").length<=22)?74:96;
    const colGap = 50;
    const rowGap = vertical?33:24;
    const padX = 16;
    const padY = 16;

    const width = padX * 2 + (maxCol + 1) * nodeW + maxCol * colGap;
    const height = padY * 2 + (maxRow + 1) * nodeH + maxRow * rowGap;

    const pos = new Map();
    arch.nodes.forEach((n) => {
      const x = padX + (n.col || 0) * (nodeW + colGap);
      const y = padY + ((n.row || 0)-minRow) * (nodeH + rowGap);
      pos.set(n.id, { x, y, cx: x + nodeW / 2, cy: y + nodeH / 2, node: n });
    });

    const markerId = "arrow-" + Math.random().toString(36).slice(2, 8);
    const edgesSvg = (arch.edges || [])
      .map(([fromId, toId]) => {
        const a = pos.get(fromId);
        const b = pos.get(toId);
        if (!a || !b) return "";
        const x=a.x+nodeW, y=a.cy, end=b.x-6, middle=(x+end)/2;
        let d=`M${x} ${y} C${middle} ${y},${middle} ${b.cy},${end} ${b.cy}`;
        if(a.node.col===b.node.col){
          const sign=a.y<b.y?1:-1;
          d=`M${a.cx} ${a.cy+sign*nodeH/2} V${b.cy-sign*(nodeH/2+6)}`;
        }else if(b.node.col-a.node.col>1){
          const lane=a.y-12;
          d=`M${x} ${y} H${x+18} V${lane} H${end-20} V${b.cy+20} H${end}`;
        }
        return `<g class="connection" data-from="${esc(fromId)}" data-to="${esc(toId)}"><path class="arch-edge" d="${d}" marker-end="url(#${markerId})"/><path class="signal" d="${d}"/></g>`;
      })
      .join("");

    const nodesSvg = arch.nodes
      .map((n) => {
        const p = pos.get(n.id);
        const toneClass =
          n.tone === "primary"
            ? "arch-node-primary"
            : n.tone === "teal"
            ? "arch-node-teal"
            : "";
        const split=(text,size)=>{
          const parts=[];
          while(text.length>size){
            const cut=Math.max(text.lastIndexOf(" ",size),text.lastIndexOf("_",size));
            const index=cut>size/2 ? cut+1 : size;
            parts.push(text.slice(0,index));text=text.slice(index);
          }
          return [...parts,text];
        };
        const title=split(n.label,21), sub=split(n.sub||"",22);
        const top=(nodeH-title.length*19-sub.length*16-5)/2;
        return `
          <g class="arch-node ${toneClass}" tabindex="0" role="button" aria-pressed="false" aria-label="${esc(n.label)} · ${esc(n.sub)}" data-node="${esc(n.id)}" transform="translate(${p.x}, ${p.y})">
            <rect class="arch-node-rect" width="${nodeW}" height="${nodeH}" rx="14"/>
            ${title.map((t,i)=>`<text class="arch-node-title" x="96" y="${top+15+19*i}" text-anchor="middle">${esc(t)}</text>`).join("")}
            ${sub.map((t,i)=>`<text class="arch-node-sub" x="96" y="${top+title.length*19+17+i*16}" text-anchor="middle">${esc(t)}</text>`).join("")}
          </g>`;
      })
      .join("");

    return `
      <div class="diagram-tools"><span>Selecciona un elemento para ver sus conexiones.</span>
        <button type="button" class="diagram-zoom" aria-pressed="false">Ampliar</button></div>
      <div class="diagram-frame${vertical?" vertical":""}" tabindex="0" aria-label="Diagrama desplazable">
        <svg class="arch-svg" style="--diagram-width:${Math.round(width*.87)}px" viewBox="0 0 ${width} ${height}" role="group" aria-label="Diagrama de arquitectura del módulo">
          <defs>
            <marker id="${markerId}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 8 5 L 0 9 z" style="fill:var(--wire);stroke:none"></path>
            </marker>
          </defs>
          ${edgesSvg}
          ${nodesSvg}
        </svg>
      </div>
      <div class="route-info" role="status"></div>
    `;
  }

  function bindDiagram(){
    const frame=document.querySelector(".diagram-frame");
    if(!frame)return;
    const nodes=[...frame.querySelectorAll("[data-node]")];
    const lines=[...frame.querySelectorAll(".connection")];
    const status=document.querySelector(".route-info");
    const zoom=document.querySelector(".diagram-zoom");
    zoom.onclick=()=>{
      const expanded=frame.classList.toggle("is-large");
      zoom.setAttribute("aria-pressed",expanded);
      zoom.textContent=expanded?"Ajustar":"Ampliar";
    };
    function select(node){
      const id=node?.dataset.node;
      const names=new Map(nodes.map(n=>[n.dataset.node,n.getAttribute("aria-label").split(" · ")[0]]));
      const links=[];
      lines.forEach(line=>{
        const {from,to}=line.dataset;
        const active=from===id||to===id;
        if(active)links.push(names.get(from)+" → "+names.get(to));
        line.classList.toggle("is-dim",!!id&&!active);
      });
      nodes.forEach(n=>n.setAttribute("aria-pressed",String(n===node)));
      status.textContent=links.join("   •   ");
      if(node)frame.scrollLeft+=node.getBoundingClientRect().left-frame.getBoundingClientRect().left+(node.getBoundingClientRect().width-frame.clientWidth)/2;
    }
    nodes.forEach(n=>{
      n.onclick=()=>select(n.getAttribute("aria-pressed")==="true"?null:n);
      n.onkeydown=e=>{
        if(["Enter"," "].includes(e.key)){e.preventDefault();n.onclick()}
        if(e.key==="Escape")select(null);
      };
    });
  }

  function renderSidebarGroups(activeSlug, activeCompanion = "") {
    const q = norm(state.sidebarFilter.trim());
    return CATEGORIES.map((cat) => {
      const items = MODULES.filter(
        (m) =>
          m.category === cat.id &&
          (!q ||
            norm(
              m.title +
                " " +
                m.slug +
                " " +
                (m.companions || []).map((c) => c.name + " " + c.id).join(" ")
            ).includes(q))
      );
      if (items.length === 0) return "";
      const containsActive = items.some((m) => m.slug === activeSlug);
      const isOpen = containsActive || Boolean(q) || cat.id === "rrhh";
      return `
        <details class="sidebar-group"${isOpen ? " open" : ""}>
          <summary>
            <span>${esc(cat.name)}</span>
            ${ICONS.chev}
          </summary>
          <ul class="sidebar-list">
            ${items
              .map((m) => {
                const comps = m.companions || [];
                const isParentActive = m.slug === activeSlug && !activeCompanion;
                const showSubs = comps.length && (m.slug === activeSlug || Boolean(q));
                const subHtml = showSubs
                  ? `<ul class="sidebar-sublist">${comps
                      .map(
                        (c) =>
                          `<li><a class="sidebar-sublink${m.slug === activeSlug && activeCompanion === c.id ? " is-active" : ""}" href="#/modulo/${encodeURIComponent(m.slug)}/complemento/${encodeURIComponent(c.id)}"${m.slug === activeSlug && activeCompanion === c.id ? ' aria-current="page"' : ""}>↳ ${esc(c.name)}</a></li>`
                      )
                      .join("")}</ul>`
                  : "";
                return `<li><a class="sidebar-link${isParentActive ? " is-active" : ""}" href="#/modulo/${encodeURIComponent(m.slug)}"${isParentActive ? ' aria-current="page"' : ""}>${esc(m.title)}${comps.length && !showSubs ? ` <span class="sidebar-badge" title="Incluye complemento">+${comps.length}</span>` : ""}</a>${subHtml}</li>`;
              })
              .join("")}
          </ul>
        </details>
      `;
    }).join("");
  }

  function renderCodeBlock(label, code) {
    return `
      <div class="code-block">
        <div class="code-head">
          <span>${esc(label)}</span>
          <button type="button" class="copy-btn" data-copy="${esc(code)}">
            ${ICONS.copy}
            <span>Copiar</span>
          </button>
        </div>
        <pre><code>${esc(code)}</code></pre>
      </div>
    `;
  }

  function renderDoc(slug, requested) {
    cleanupScrollSpy();
    const base = MOD_MAP.get(slug);
    const ports = base?.ports;
    const release = ports && Object.hasOwn(ports, requested) ? requested : "17";
    const mod = ports ? ports[release] : base;
    if (!mod) {
      location.hash = "#/";
      return;
    }

    const cat = CAT_MAP.get(mod.category);
    const idx = MODULES.findIndex((m) => m.slug === slug);
    const prevMod = idx > 0 ? MODULES[idx - 1] : null;
    const nextMod = idx < MODULES.length - 1 ? MODULES[idx + 1] : null;

    document.title = `${mod.title} · Odoo ${mod.version.split(".")[0]} · JDA Solutions`;
    setMetaDescription(mod.tagline || mod.title);
    const shareUrl = `${SHARE_BASE}/modulo/${encodeURIComponent(mod.slug)}/`;
    const versions = ports ? `<nav class="releases" aria-label="Versión de Odoo">
      ${Object.entries(ports).map(([key,port]) =>
        `<a href="#/modulo/${slug}/${key}" ${release === key ? 'aria-current="page"' : ''} title="v${esc(port.version)}">${key === "local" ? "Anterior · " + esc(port.version) : "Odoo " + key}</a>`
      ).join("")}
    </nav>` : "";
    setMobileMenuVisible(true);
    updateTopNav(slug);

    const extDepMap = new Map((mod.external_depends || []).map((x) => [x.slug, x]));
    const dependsHtml = mod.depends
      .map((d) =>
        MOD_MAP.has(d)
          ? `<a class="dep-chip" href="#/modulo/${encodeURIComponent(d)}">${esc(d)}</a>`
          : extDepMap.has(d)
          ? `<a class="dep-chip dep-ext" href="${esc(extDepMap.get(d).github_url)}" target="_blank" rel="noopener noreferrer" title="Dependencia externa (${esc(extDepMap.get(d).author)})">${esc(d)} ↗</a>`
          : `<span class="dep-chip">${esc(d)}</span>`
      )
      .join("");

    const tocItems = [
      { id: "manual", label: "Manual paso a paso" },
      { id: "descripcion", label: "Alcance" },
      ...(mod.highlights.length ? [{ id: "funcionalidades", label: "Funcionalidades clave" }] : []),
      { id: "arquitectura", label: "Arquitectura y flujo" },
      ...(mod.usage_steps.length ? [{ id: "uso", label: "Configuración y uso" }] : []),
      { id: "vistas", label: "Vistas" },
      { id: "referencia", label: "Referencia técnica" },
      { id: "instalacion", label: "Instalación y pruebas" },
    ];

    const modelsNewHtml =
      mod.models_new.length > 0
        ? `<h3>Modelos nuevos (${mod.models_new.length})</h3>
           <div class="table-wrap">
             <table class="data-table">
               <thead>
                 <tr><th>Modelo</th><th>Tipo</th><th>Campos</th><th>Métodos</th><th>Descripción</th></tr>
               </thead>
               <tbody>
                 ${mod.models_new
                   .map(
                     (m) => `<tr>
                       <td><code>${esc(m.name)}</code></td>
                       <td>${m.transient ? "Wizard" : "Persistente"}</td>
                       <td class="tabular">${m.fields}</td>
                       <td class="tabular">${m.methods}</td>
                       <td>${esc(m.description || "—")}</td>
                     </tr>`
                   )
                   .join("")}
               </tbody>
             </table>
           </div>`
        : "";

    const modelsExtHtml =
      mod.models_ext.length > 0
        ? `<h3>Modelos estándar extendidos (${mod.models_ext.length})</h3>
           <div class="file-chip-list">
             ${mod.models_ext.map((m) => `<span class="file-chip">${esc(m)}</span>`).join("")}
           </div>`
        : "";

    const controllersHtml =
      mod.controllers && mod.controllers.length > 0
        ? `<h3>Rutas HTTP y controladores (${mod.controllers.length})</h3>
           <div class="table-wrap">
             <table class="data-table">
               <thead><tr><th>Ruta</th><th>Método</th><th>Archivo</th></tr></thead>
               <tbody>
                 ${mod.controllers
                   .map(
                     (c) => `<tr>
                       <td>${c.routes.map((r) => `<code>${esc(r)}</code>`).join(" ")}</td>
                       <td><code>${esc(c.method)}</code></td>
                       <td>${esc(c.file)}</td>
                     </tr>`
                   )
                   .join("")}
               </tbody>
             </table>
           </div>`
        : "";

    const assetsHtml =
      mod.js_files.length || mod.xml_views.length || mod.report_files.length
        ? `<h3>Vistas, reportes y activos OWL / JS</h3>
           ${mod.js_files.length ? `<div class="file-chip-list">${mod.js_files.map((f) => `<span class="file-chip">${esc(f)}</span>`).join("")}</div>` : ""}
           ${mod.report_files.length ? `<div class="file-chip-list">${mod.report_files.map((f) => `<span class="file-chip">${esc(f)}</span>`).join("")}</div>` : ""}
           ${mod.xml_views.length ? `<div class="file-chip-list">${mod.xml_views.slice(0, 14).map((f) => `<span class="file-chip">${esc(f)}</span>`).join("")}${mod.xml_views.length > 14 ? `<span class="file-chip">+${mod.xml_views.length - 14} archivos XML</span>` : ""}</div>` : ""}`
        : "";

    const aclHtml =
      mod.acl && mod.acl.length > 0
        ? `<details class="tech-details">
             <summary>
               <span>Permisos de acceso ACL (<code>ir.model.access.csv</code> · ${mod.acl.length} reglas)</span>
               ${ICONS.chev}
             </summary>
             <div class="table-wrap">
               <table class="data-table">
                 <thead><tr><th>Modelo</th><th>Grupo</th><th>R</th><th>W</th><th>C</th><th>U</th></tr></thead>
                 <tbody>
                   ${mod.acl
                     .map(
                       (a) => `<tr>
                         <td><code>${esc(a.model)}</code></td>
                         <td>${esc(a.group)}</td>
                         <td class="${a.r ? "perm-yes" : "perm-no"}">${a.r ? "1" : "0"}</td>
                         <td class="${a.w ? "perm-yes" : "perm-no"}">${a.w ? "1" : "0"}</td>
                         <td class="${a.c ? "perm-yes" : "perm-no"}">${a.c ? "1" : "0"}</td>
                         <td class="${a.u ? "perm-yes" : "perm-no"}">${a.u ? "1" : "0"}</td>
                       </tr>`
                     )
                     .join("")}
                 </tbody>
               </table>
             </div>
           </details>`
        : "";

    const main = document.getElementById("app-main");
    main.innerHTML = `
      <div class="docs-layout">
        <div id="sidebar-backdrop" class="sidebar-backdrop"></div>
        <aside id="doc-sidebar" class="doc-sidebar" aria-label="Navegación de módulos">
          <div class="sidebar-filter-wrap">
            ${ICONS.search}
            <input id="sidebar-filter" class="sidebar-filter" type="search" placeholder="Filtrar módulos…" value="${esc(state.sidebarFilter)}" aria-label="Filtrar lista lateral de módulos" />
          </div>
          <div id="sidebar-groups">
            ${renderSidebarGroups(slug)}
          </div>
        </aside>

        <div class="doc-article-wrap">
          <article class="doc-article">
            <div class="breadcrumbs-row">
              <nav class="breadcrumbs" aria-label="Ruta de navegación">
                <a href="#/">Catálogo</a>
                <span aria-hidden="true">/</span>
                <span>${esc(cat ? cat.name : mod.category)}</span>
                <span aria-hidden="true">/</span>
                <span>${esc(mod.slug)}</span>
              </nav>
              <button type="button" class="share-link-btn" data-share-url="${esc(shareUrl)}" title="Copiar enlace compartible con vista previa">${ICONS.share}<span>Compartir</span></button>
            </div>

            <header class="doc-header">
              <div class="doc-cover">
                <canvas class="city" aria-hidden="true"></canvas>
                <h1>${esc(mod.title)}</h1>
                <code>${esc(mod.slug)}</code>
              </div>
              ${versions}
              <p class="doc-lead">${esc(mod.tagline)}</p>
              ${mod.repo_url || mod.zip_url || mod.apps_url ? `<p class="repo-bar">
                ${mod.repo_url ? `<a class="repo-link" href="${esc(mod.repo_url)}" target="_blank" rel="noopener noreferrer"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg><span>Ver código</span><code>${esc(mod.branch || "17.0")}/${esc(mod.slug)}</code></a>` : ""}
                ${mod.zip_url ? `<a class="repo-link zip-link" href="${esc(mod.zip_url)}" target="_blank" rel="noopener noreferrer"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m0 0-4-4m4 4 4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg><span>Descargar .zip</span><code>${esc(mod.slug)}.zip</code></a>` : ""}
                ${mod.apps_url ? `<a class="repo-link apps-link" href="${esc(mod.apps_url)}" target="_blank" rel="noopener noreferrer"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg><span>Odoo Apps</span>${mod.apps_downloads ? `<span class="apps-dl-badge">↓ ${esc(String(mod.apps_downloads))}</span>` : ""}</a>` : ""}
              </p>` : ""}
              <details class="specs"><summary>Ficha técnica <span>v${esc(mod.version)}</span>${ICONS.chev}</summary>
              <div class="meta-strip">
                <div class="meta-item">
                  <span class="meta-label">Versión</span>
                  <span class="meta-value">${esc(mod.version)}</span>
                </div>
                <div class="meta-item">
                  <span class="meta-label">Licencia</span>
                  <span class="meta-value">${esc(mod.license)} · Gratis</span>
                </div>
                <div class="meta-item">
                  <span class="meta-label">Código Python</span>
                  <span class="meta-value">${mod.py_lines.toLocaleString("es-MX")} líneas</span>
                </div>
                <div class="meta-item">
                  <span class="meta-label">Pruebas</span>
                  <span class="meta-value">${mod.test_files.length ? `${mod.test_methods || mod.test_files.length} métodos` : "Manual"}</span>
                </div>
                <div class="meta-item" style="grid-column: 1 / -1;">
                  <span class="meta-label">Dependencias</span>
                  <div class="depends-list">${dependsHtml}</div>
                </div>
                ${mod.repo_url ? `<div class="meta-item" style="grid-column: 1 / -1;">
                  <span class="meta-label">Código fuente y descarga</span>
                  <span class="meta-value"><a href="${esc(mod.repo_url)}" target="_blank" rel="noopener noreferrer"><code>${esc(mod.branch || "17.0")}/${esc(mod.slug)}</code></a>${mod.zip_url ? ` · <a href="${esc(mod.zip_url)}" target="_blank" rel="noopener noreferrer"><code>${esc(mod.slug)}.zip</code></a>` : ""}${mod.apps_url ? ` · <a href="${esc(mod.apps_url)}" target="_blank" rel="noopener noreferrer">Odoo Apps Store</a>` : ""}</span>
                </div>` : ""}
              </div></details>
            </header>

            ${
              mod.external_depends && mod.external_depends.length
                ? `<div class="ext-deps-box" role="note">
                    <strong>Dependencia${mod.external_depends.length > 1 ? "s" : ""} externa${mod.external_depends.length > 1 ? "s" : ""} requerida${mod.external_depends.length > 1 ? "s" : ""} (de terceros, no incluida${mod.external_depends.length > 1 ? "s" : ""} en este repositorio):</strong>
                    <ul>
                      ${mod.external_depends
                        .map(
                          (x) =>
                            `<li><code>${esc(x.slug)}</code> · <span>${esc(x.name)}</span> (${esc(x.author)}, ${esc(x.license)}) — <a href="${esc(x.github_url)}" target="_blank" rel="noopener noreferrer">GitHub original</a> · <a href="${esc(x.apps_url)}" target="_blank" rel="noopener noreferrer">Odoo Apps</a></li>`
                        )
                        .join("")}
                    </ul>
                  </div>`
                : ""
            }
            ${
              mod.companions && mod.companions.length
                ? `<div class="companion-strip" role="navigation" aria-label="Servicios complemento">
                    ${mod.companions
                      .map(
                        (c) => `<a class="companion-pill" href="#/modulo/${encodeURIComponent(mod.slug)}/complemento/${encodeURIComponent(c.id)}">
                          <span class="companion-pill-kind">${esc(c.kind || "Complemento")}</span>
                          <strong>${esc(c.name)}</strong>
                          <span class="companion-pill-cta">Ver portal y arquitectura →</span>
                        </a>`
                      )
                      .join("")}
                  </div>`
                : ""
            }
            ${
              mod.deploy_notes
                ? `<div class="callout" role="note">
                    ${ICONS.alert}
                    <div><strong>Nota de despliegue:</strong> ${esc(mod.deploy_notes)}</div>
                  </div>`
                : ""
            }

            <nav class="doc-shortcuts" aria-label="Secciones del manual">
              ${tocItems.map(({id,label})=>`<button type="button" data-jump="${id}">${({manual:"Manual",funcionalidades:"Funciones",arquitectura:"Diagrama",uso:"Configuración",referencia:"Referencia",instalacion:"Instalación"})[id]||label}</button>`).join("")}
            </nav>
            <section id="manual" class="doc-section"></section>
            <section id="descripcion" class="doc-section">
              <h2>Alcance</h2>
              ${mod.overview.map((p) => `<p>${esc(p)}</p>`).join("")}
            </section>

            ${
              mod.highlights.length
                ? `<section id="funcionalidades" class="doc-section">
                    <h2>Funcionalidades clave</h2>
                    <ul class="check-list">
                      ${mod.highlights.map((h) => `<li>${ICONS.check}<span>${esc(h)}</span></li>`).join("")}
                    </ul>
                  </section>`
                : ""
            }

            <section id="arquitectura" class="doc-section">
              <h2>Arquitectura y flujo</h2>
              ${renderArchitectureSvg(mod.architecture)}
            </section>

            ${
              mod.usage_steps.length
                ? `<section id="uso" class="doc-section">
                    <h2>Configuración y uso</h2>
                    <ol class="step-list">
                      ${mod.usage_steps.map((s) => `<li><span>${esc(s)}</span></li>`).join("")}
                    </ol>
                  </section>`
                : ""
            }

            ${viewList(mod, esc)}
            <section id="referencia" class="doc-section">
              <h2>Referencia técnica</h2>
              ${modelsNewHtml}
              ${modelsExtHtml}
              ${controllersHtml}
              ${assetsHtml}
              ${aclHtml}
            </section>

            <section id="instalacion" class="doc-section">
              <h2>Instalación y pruebas</h2>
              ${renderCodeBlock("Instalar módulo", mod.cli.install)}
              ${renderCodeBlock("Actualizar módulo", mod.cli.update)}
              ${mod.cli.test ? renderCodeBlock("Ejecutar suite de pruebas", mod.cli.test) : ""}
            </section>

            <nav class="doc-pager" aria-label="Navegación entre módulos">
              ${
                prevMod
                  ? `<a class="pager-card prev" href="#/modulo/${encodeURIComponent(prevMod.slug)}">
                      <span class="pager-dir">Anterior</span>
                      <span class="pager-title">${esc(prevMod.title)}</span>
                    </a>`
                  : `<div></div>`
              }
              ${
                nextMod
                  ? `<a class="pager-card next" href="#/modulo/${encodeURIComponent(nextMod.slug)}">
                      <span class="pager-dir">Siguiente</span>
                      <span class="pager-title">${esc(nextMod.title)}</span>
                    </a>`
                  : `<div></div>`
              }
            </nav>
          </article>
        </div>

        <aside class="doc-toc" aria-label="En esta página">
          <p class="toc-title">En esta página</p>
          <ul class="toc-list">
            ${tocItems.map((t, i) => `<li><a class="toc-link${i === 0 ? " is-active" : ""}" href="#${t.id}" data-toc-link="${t.id}">${esc(t.label)}</a></li>`).join("")}
          </ul>
        </aside>
      </div>
    `;

    document.querySelectorAll("[data-jump]").forEach(button => {
      button.onclick = () => document.getElementById(button.dataset.jump)?.scrollIntoView();
    });
    setActiveToc("manual");
    installGuide(mod, release, esc);
    styleChapters(mod);
    bindDiagram();
    startScene(idx + 1);
    // Sidebar filter
    const sbFilter = document.getElementById("sidebar-filter");
    if (sbFilter) {
      sbFilter.addEventListener("input", (e) => {
        state.sidebarFilter = e.target.value;
        const container = document.getElementById("sidebar-groups");
        if (container) container.innerHTML = renderSidebarGroups(slug);
      });
    }

    // Mobile drawer backdrop
    const backdrop = document.getElementById("sidebar-backdrop");
    if (backdrop) {
      backdrop.addEventListener("click", () => toggleDrawer(false));
    }

    // Smooth TOC anchor clicks without breaking hash route
    document.querySelectorAll("[data-toc-link]").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        const target = document.getElementById(a.getAttribute("data-toc-link"));
        if (target) {
          target.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "start" });

        }
      });
    });

    // Copy buttons
    document.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const text = btn.getAttribute("data-copy");
        try {
          await navigator.clipboard.writeText(text);
        } catch (err) {
          const ta = document.createElement("textarea");
          ta.value = text;
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        btn.classList.add("is-copied");
        btn.innerHTML = `${ICONS.copied}<span>Copiado</span>`;
        setTimeout(() => {
          btn.classList.remove("is-copied");
          btn.innerHTML = `${ICONS.copy}<span>Copiar</span>`;
        }, 1600);
      });
    });

    // Shareable SEO preview link buttons
    document.querySelectorAll("[data-share-url]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const text = btn.getAttribute("data-share-url");
        try {
          await navigator.clipboard.writeText(text);
        } catch (err) {
          const ta = document.createElement("textarea");
          ta.value = text;
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        btn.classList.add("is-copied");
        btn.innerHTML = `${ICONS.copied}<span>Enlace copiado</span>`;
        setTimeout(() => {
          btn.classList.remove("is-copied");
          btn.innerHTML = `${ICONS.share}<span>Compartir</span>`;
        }, 1800);
      });
    });

    setupScrollSpy(tocItems.map(t=>t.id),mod.architecture);
    window.scrollTo({top:0,behavior:"instant"});
  }

  function setActiveToc(id) {
    const short = document.querySelector(".doc-shortcuts");
    const reader=document.querySelector(".docs-layout");
    if(reader && chapters[id])reader.dataset.current=chapters[id][0];
    if (short) {
      short.querySelectorAll("button").forEach(btn=>{
        const active=btn.dataset.jump===id;
        btn.setAttribute("aria-current",active?"location":"false");
        if(active && short.clientWidth) short.scrollLeft=btn.offsetLeft-(short.clientWidth-btn.offsetWidth)/2;
      });
    }
    document.querySelectorAll("[data-toc-link]").forEach((el) => {
      el.classList.toggle("is-active", el.getAttribute("data-toc-link") === id);
    });
  }

  function setupScrollSpy(ids,arch) {
    const sections=ids.map(id=>document.getElementById(id)).filter(Boolean);
    const shortcuts=document.querySelector(".doc-shortcuts");
    const top=document.querySelector(".topbar");
    let pending=0,active="";
    function measure(){
      pending=0;
      const article=shortcuts.closest("article");
      const bounds=article.getBoundingClientRect();
      const fraction=Math.max(0,Math.min(1,(top.offsetHeight-bounds.top)/Math.max(1,bounds.height-innerHeight+top.offsetHeight)));
      article.style.setProperty("--read",fraction);
      const threshold=top.offsetHeight+shortcuts.offsetHeight+56;
      const id=sections.filter(el=>el.getBoundingClientRect().top<=threshold).pop()?.id || ids[0];
      if(id!==active){active=id;setActiveToc(id)}
    }
    function update(){if(!pending)pending=requestAnimationFrame(measure)}
    function reflow(){
      const diagram=document.getElementById("arquitectura");
      diagram.querySelectorAll(".diagram-tools,.diagram-frame,.route-info").forEach(el=>el.remove());
      diagram.insertAdjacentHTML("beforeend",renderArchitectureSvg(arch));
      bindDiagram();
    }
    narrowFlow.addEventListener("change",reflow);
    window.addEventListener("scroll",update,{passive:true});
    window.addEventListener("resize",update);
    update();
    scrollSpyObserver={disconnect(){
      window.removeEventListener("scroll",update);
      window.removeEventListener("resize",update);
      narrowFlow.removeEventListener("change",reflow);
      cancelAnimationFrame(pending);
    }};
  }

  function cleanupScrollSpy() {
    if (scrollSpyObserver) {
      scrollSpyObserver.disconnect();
      scrollSpyObserver = null;
    }
  }

  function updateTopNav(active) {
    document.querySelectorAll("[data-nav]").forEach((el) => {
      el.classList.toggle("is-active", el.getAttribute("data-nav") === active);
    });
  }

  function setMobileMenuVisible(show) {
    const btn = document.getElementById("mobile-menu-btn");
    if (btn) btn.hidden = !show;
  }

  function toggleDrawer(forceOpen) {
    const sidebar = document.getElementById("doc-sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    const btn = document.getElementById("mobile-menu-btn");
    if (!sidebar || !backdrop) return;
    const isOpen = typeof forceOpen === "boolean" ? forceOpen : !sidebar.classList.contains("is-open");
    sidebar.classList.toggle("is-open", isOpen);
    backdrop.classList.toggle("is-open", isOpen);
    if (btn) btn.setAttribute("aria-expanded", String(isOpen));
  }

  function renderCompanion(slug, companionId) {
    cleanupScrollSpy();
    const mod = MOD_MAP.get(slug);
    const comp = mod && (mod.companions || []).find((c) => c.id === companionId);
    if (!mod || !comp) {
      renderDoc(slug);
      return;
    }
    const cat = CAT_MAP.get(mod.category);
    document.title = `${comp.name} · ${mod.title} · JDA Solutions`;
    setMetaDescription(comp.summary || mod.tagline || comp.name);
    setMobileMenuVisible(true);
    updateTopNav(slug);

    const main = document.getElementById("app-main");
    main.innerHTML = `
      <div class="docs-layout">
        <div id="sidebar-backdrop" class="sidebar-backdrop"></div>
        <aside id="doc-sidebar" class="doc-sidebar" aria-label="Navegación de módulos">
          <div class="sidebar-filter-wrap">
            ${ICONS.search}
            <input id="sidebar-filter" class="sidebar-filter" type="search" placeholder="Filtrar módulos…" value="${esc(state.sidebarFilter)}" aria-label="Filtrar lista lateral de módulos" />
          </div>
          <div id="sidebar-groups">${renderSidebarGroups(slug, comp.id)}</div>
        </aside>
        <div class="doc-article-wrap">
          <article class="doc-article companion-page">
            <nav class="breadcrumbs" aria-label="Ruta de navegación">
              <a href="#/">Catálogo</a>
              <span aria-hidden="true">/</span>
              <span>${esc(cat ? cat.name : "")}</span>
              <span aria-hidden="true">/</span>
              <a href="#/modulo/${encodeURIComponent(mod.slug)}">${esc(mod.slug)}</a>
              <span aria-hidden="true">/</span>
              <span>${esc(comp.id)}</span>
            </nav>

            <header class="doc-header">
              <div class="doc-cover">
                <canvas class="city" aria-hidden="true"></canvas>
                <h1>${esc(comp.name)}</h1>
                <code>${esc(comp.stack || comp.id)}</code>
              </div>
              <p class="doc-lead">${esc(comp.summary || "")}</p>
              <p class="repo-bar">
                ${comp.repo_url ? `<a class="repo-link" href="${esc(comp.repo_url)}" target="_blank" rel="noopener noreferrer"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg><span>Ver código</span><code>${esc(comp.slug || comp.id)}</code></a>` : ""}
                ${comp.zip_url ? `<a class="repo-link" href="${esc(comp.zip_url)}" target="_blank" rel="noopener noreferrer"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m0 0-4-4m4 4 4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg><span>Descargar .zip</span><code>${esc((comp.slug || comp.id) + ".zip")}</code></a>` : ""}
                <a class="repo-link" href="#/modulo/${encodeURIComponent(mod.slug)}"><span>← Volver a</span><code>${esc(mod.slug)}</code></a>
              </p>
              <div class="callout" role="note">
                ${ICONS.alert}
                <div><strong>Servicio complemento v${esc(comp.version || "1.0.0")} (${esc(comp.license || "LGPL-3")}):</strong> Se ejecuta junto a <code>${esc(mod.slug)}</code> y admite nombre y logotipo de cualquier empresa vía <code>config.json</code> (<code>companyName</code> y <code>companyLogo</code>).</div>
              </div>
            </header>

            ${comp.portal_image ? `<section id="portal" class="doc-section">
              <h2>Portal web de vinculación QR (marca configurable)</h2>
              <p>Vista real de <code>dashboard.html</code> con nombre genérico (<code>Tu Empresa Demo</code>). Al definir <code>companyLogo</code> en <code>config.json</code> (URL o archivo local <code>logo.png</code>/<code>svg</code>/<code>webp</code>), tu logotipo reemplaza automáticamente la cabecera.</p>
              <figure class="companion-figure">
                <img src="${esc(comp.portal_image)}" alt="Panel web de ${esc(comp.name)}" loading="lazy" />
              </figure>
            </section>` : ""}

            ${comp.overview && comp.overview.length ? `<section id="descripcion" class="doc-section">
              <h2>Qué resuelve</h2>
              ${comp.overview.map((p) => `<p>${esc(p)}</p>`).join("")}
            </section>` : ""}

            ${comp.architecture ? `<section id="arquitectura" class="doc-section">
              <h2>Arquitectura y flujo</h2>
              ${comp.diagram_image ? `<figure class="companion-figure"><img src="${esc(comp.diagram_image)}" alt="Diagrama de ${esc(comp.name)}" loading="lazy" /></figure>` : ""}
              ${renderArchitectureSvg(comp.architecture)}
            </section>` : ""}

            ${comp.endpoints && comp.endpoints.length ? `<section id="endpoints" class="doc-section">
              <h2>Endpoints HTTP</h2>
              <div class="table-wrap">
                <table class="data-table">
                  <thead><tr><th>Método</th><th>Ruta</th><th>Función</th></tr></thead>
                  <tbody>
                    ${comp.endpoints.map(([m, r, d]) => `<tr><td><span class="http-badge http-${esc(m.toLowerCase())}">${esc(m)}</span></td><td><code>${esc(r)}</code></td><td>${esc(d)}</td></tr>`).join("")}
                  </tbody>
                </table>
              </div>
            </section>` : ""}

            ${comp.menus && comp.menus.length ? `<section id="menus" class="doc-section">
              <h2>Menús interactivos (<code>MENU_SPECS</code>)</h2>
              <div class="companion-menus-grid">
                ${comp.menus.map(([key, title, opts]) => `<div class="companion-menu-card">
                  <strong><code>${esc(key)}</code> · ${esc(title)}</strong>
                  <ul>${opts.map((o) => `<li>${esc(o)}</li>`).join("")}</ul>
                </div>`).join("")}
              </div>
            </section>` : ""}

            ${comp.highlights && comp.highlights.length ? `<section id="funcionalidades" class="doc-section">
              <h2>Funcionalidades clave</h2>
              <ul class="highlights-list">${comp.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}</ul>
            </section>` : ""}

            <section id="instalacion" class="doc-section">
              <h2>Instalación y marca propia</h2>
              ${comp.install_cli ? renderCodeBlock("Terminal (Node.js)", comp.install_cli) : ""}
              ${comp.config_example ? renderCodeBlock("config.json", comp.config_example) : ""}
            </section>
          </article>
        </div>
      </div>`;

    const cityCanvas = main.querySelector(".city");
    if (cityCanvas && window.paintCity) window.paintCity(cityCanvas, slug);
    const sidebarFilter = document.getElementById("sidebar-filter");
    if (sidebarFilter) {
      sidebarFilter.addEventListener("input", () => {
        state.sidebarFilter = sidebarFilter.value;
        const groups = document.getElementById("sidebar-groups");
        if (groups) groups.innerHTML = renderSidebarGroups(slug, comp.id);
      });
    }
    const backdrop = document.getElementById("sidebar-backdrop");
    if (backdrop) backdrop.addEventListener("click", () => toggleDrawer(false));
    bindDiagram();
    main.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(btn.getAttribute("data-copy"));
          const label = btn.querySelector("span");
          if (label) { label.textContent = "Copiado"; setTimeout(() => (label.textContent = "Copiar"), 1400); }
        } catch {}
      });
    });
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function route() {
    const hash = location.hash || "#/";
    const compMatch = hash.match(/^#\/modulo\/([^/?#]+)\/complemento\/([^/?#]+)/);
    const match = hash.match(/^#\/modulo\/([^/?#]+)/);
    toggleDrawer(false);
    if (compMatch) {
      renderCompanion(decodeURIComponent(compMatch[1]), decodeURIComponent(compMatch[2]));
    } else if (match) {
      renderDoc(decodeURIComponent(match[1]), hash.split("/")[3]);
    } else {
      renderCatalog();
    }
  }

  /* ---------- Paleta de comandos (Ctrl+K / /) ---------- */
  const palette = document.getElementById("command-palette");
  const paletteInput = document.getElementById("palette-input");
  const paletteResults = document.getElementById("palette-results");

  function openPalette() {
    if (!palette) return;
    if (!palette.open) palette.showModal();
    paletteInput.value = "";
    state.paletteIndex = 0;
    renderPaletteResults("");
    paletteInput.focus();
  }

  function closePalette() {
    if (palette && palette.open) palette.close();
  }

  function renderPaletteResults(query) {
    const items = MODULES.filter((m) => moduleMatches(m, query)).slice(0, 14);
    state.paletteResults = items;
    if (state.paletteIndex >= items.length) state.paletteIndex = 0;

    if (items.length === 0) {
      paletteResults.innerHTML = `<div class="palette-empty">Sin resultados para «${esc(query)}».</div>`;
      return;
    }

    paletteResults.innerHTML = items
      .map(
        (m, i) => `
          <button type="button" class="palette-item${i === state.paletteIndex ? " is-selected" : ""}" role="option" aria-selected="${i === state.paletteIndex}" data-palette-slug="${esc(m.slug)}">
            <span class="palette-item-main">
              <span class="palette-item-title">${esc(m.title)}</span>
              <span class="palette-item-sub">${esc(m.slug)} · ${m.ports ? "Odoo 17, 18 y 19" : "v"+esc(m.version)}</span>
            </span>
            <span class="palette-item-cat">${esc(CAT_MAP.get(m.category)?.name || m.category)}</span>
          </button>
        `
      )
      .join("");

    paletteResults.querySelectorAll("[data-palette-slug]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetSlug = btn.getAttribute("data-palette-slug");
        closePalette();
        location.hash = linkFor(MOD_MAP.get(targetSlug), query);
      });
    });
  }

  function syncPaletteSelection() {
    const btns = paletteResults.querySelectorAll("[data-palette-slug]");
    btns.forEach((btn, idx) => {
      const sel = idx === state.paletteIndex;
      btn.classList.toggle("is-selected", sel);
      btn.setAttribute("aria-selected", String(sel));
      if (sel) btn.scrollIntoView({ block: "nearest" });
    });
  }

  // Global bindings
  document.getElementById("open-palette-btn").addEventListener("click", openPalette);
  document.getElementById("palette-close").addEventListener("click", closePalette);
  document.getElementById("mobile-menu-btn").addEventListener("click", () => toggleDrawer());

  palette.addEventListener("click", (e) => {
    if (e.target === palette) closePalette();
  });

  paletteInput.addEventListener("input", (e) => {
    state.paletteIndex = 0;
    renderPaletteResults(e.target.value);
  });

  paletteInput.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (state.paletteResults.length > 0) {
        state.paletteIndex = (state.paletteIndex + 1) % state.paletteResults.length;
        syncPaletteSelection();
      }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (state.paletteResults.length > 0) {
        state.paletteIndex = (state.paletteIndex - 1 + state.paletteResults.length) % state.paletteResults.length;
        syncPaletteSelection();
      }
    } else if (e.key === "Enter") {
      e.preventDefault();
      const chosen = state.paletteResults[state.paletteIndex];
      if (chosen) {
        const path = linkFor(chosen, paletteInput.value);
        closePalette();
        location.hash = path;
      }
    }
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      openPalette();
    } else if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      e.preventDefault();
      openPalette();
    }
  });

  document.getElementById("theme-toggle-btn").addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("jda_docs_theme", next);
    } catch (err) {}
  });

  window.addEventListener("hashchange", route);
  route();
})();
