/* Uygulama kabuğu: shell, router, tema, global arama, kısayollar, drag&drop. */
(function () {
  window.AppState = { tools: [], categories: [], settings: {}, previewExts: [] };

  /* ---------- Tema (§40) ---------- */
  window.applyTheme = function (mode) {
    const dark = mode === "dark" ||
      (mode === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  };
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if ((AppState.settings.theme || "system") === "system") applyTheme("system");
  });

  /* ---------- Dosya stash: ana sayfadan bırakılan dosyalar araca taşınır ----------
     Araç, kabul etmediği dosyayı almaz. Eskiden kalanlar da atılırdı: kullanıcı
     yanlış araca girip çıkınca dosyalar sessizce kaybolurdu. Artık eşleşmeyenler
     beklemede kalır; beş dakika sonra düşer ki çok sonra açılan bir araca
     beklenmedik dosya eklenmesin. */
  let stash = [];
  let stashedAt = 0;
  const STASH_TTL_MS = 5 * 60 * 1000;
  window.stashFiles = (paths) => { stash = [...paths]; stashedAt = Date.now(); };
  window.takeStash = (accept) => {
    if (!stash.length) return [];
    if (Date.now() - stashedAt > STASH_TTL_MS) { stash = []; return []; }
    const take = stash.filter((p) => (accept || []).some((e) => p.toLowerCase().endsWith(e)));
    stash = stash.filter((p) => !take.includes(p));
    return take;
  };
  /* Araçların kabul ettiği tüm uzantılar — ana sayfadaki bırakma alanı için */
  window.allAcceptedExts = () => [
    ...new Set((AppState.tools || []).flatMap((t) => t.accept || [])),
  ];
  window.currentDropTarget = null;

  /* ---------- Router ---------- */
  const routes = [
    { pattern: /^#?\/?$/, page: "home" },
    { pattern: /^#\/tools$/, page: "tools" },
    { pattern: /^#\/tools\/(?<cat>[\w-]+)$/, page: "tools" },
    { pattern: /^#\/tool\/(?<id>[\w-]+)$/, page: "tool" },
    { pattern: /^#\/settings$/, page: "settings" },
    { pattern: /^#\/about$/, page: "about" },
  ];

  function route() {
    const hash = location.hash || "#/";
    for (const r of routes) {
      const m = hash.match(r.pattern);
      if (m) return { page: r.page, params: m.groups || {} };
    }
    return { page: "home", params: {} };
  }

  function renderPage() {
    window.currentDropTarget = null;
    if (window.hideDropOverlay) window.hideDropOverlay();   // sayfa değişirken artık kalmasın
    const { page, params } = route();
    const content = document.getElementById("page-root");
    content.innerHTML = "";
    const pageEl = el("div", { class: "page" });
    content.append(pageEl);
    (Pages[page] || Pages.home)(pageEl, params);
    renderSidebar();
    document.querySelector(".content").scrollTop = 0;
  }
  window.addEventListener("hashchange", renderPage);

  /* ---------- Sidebar (§11) ---------- */
  const NAV = [
    { hash: "#/", icon: "home", label: "Ana Sayfa" },
    { hash: "#/tools", icon: "grid", label: "Tüm Araçlar" },
    { hash: "#/tool/merge", icon: "merge", label: "Birleştir" },
    { hash: "#/tool/split", icon: "split", label: "Ayır" },
    { hash: "#/tools/from-pdf", icon: "word", label: "Dönüştür" },
    { hash: "#/tools/pages", icon: "organize", label: "Sayfa Yönetimi" },
    { hash: "#/tools/security", icon: "lock", label: "Güvenlik" },
    { hash: "#/tool/ocr", icon: "scan", label: "OCR / Tarama" },
    { hash: "#/tools/optimize", icon: "compress", label: "Optimizasyon" },
  ];

  window.renderSidebar = function () {
    const side = document.getElementById("sidebar");
    const current = location.hash || "#/";
    side.innerHTML = "";
    side.append(el("div", { class: "logo" },
      el("img", { class: "mark-img", src: "/assets/logo.svg", alt: "PDF Master Pro" }),
      el("span", null, "Master Pro")));
    for (const item of NAV) {
      side.append(el("a", {
        class: "nav-item" + (current === item.hash ? " active" : ""),
        href: item.hash, title: item.label,
      }, el("span", { html: icon(item.icon) }), el("span", null, item.label)));
    }
    const favs = (AppState.settings.favorites || [])
      .map((id) => AppState.tools.find((t) => t.id === id))
      .filter(Boolean);
    if (favs.length) {
      side.append(el("div", { class: "nav-section" }, "Sık Kullanılanlar"));
      for (const t of favs.slice(0, 6)) {
        side.append(el("a", {
          class: "nav-item" + (current === "#/tool/" + t.id ? " active" : ""),
          href: "#/tool/" + t.id, title: t.title,
        }, el("span", { html: icon(t.icon) }), el("span", null, t.title)));
      }
    }
    side.append(
      el("div", { class: "spacer" }),
      el("hr"),
      el("a", {
        class: "nav-item" + (current === "#/settings" ? " active" : ""),
        href: "#/settings", title: "Ayarlar",
      }, el("span", { html: icon("settings") }), el("span", null, "Ayarlar")),
      el("a", {
        class: "nav-item" + (current === "#/about" ? " active" : ""),
        href: "#/about", title: "Hakkında",
      }, el("span", { html: icon("info") }), el("span", null, "Hakkında")));
  };

  /* ---------- Global Arama (§55) ---------- */
  function setupSearch() {
    const input = document.getElementById("search-input");
    const resultsWrap = document.getElementById("search-results");
    let focusIndex = -1;

    function closeResults() { resultsWrap.style.display = "none"; focusIndex = -1; }

    function doSearch(q) {
      resultsWrap.innerHTML = "";
      focusIndex = -1;
      if (!q.trim()) { closeResults(); return; }
      const norm = q.toLocaleLowerCase("tr");
      const toolHits = AppState.tools.filter((t) =>
        (t.title + " " + t.description + " " + t.id).toLocaleLowerCase("tr").includes(norm)).slice(0, 8);
      const recentHits = (AppState.settings.recent_files || []).filter((r) =>
        r.name.toLocaleLowerCase("tr").includes(norm)).slice(0, 4);
      if (!toolHits.length && !recentHits.length) { closeResults(); return; }
      if (toolHits.length) {
        resultsWrap.append(el("div", { class: "group-label" }, "Araçlar"));
        toolHits.forEach((t) => resultsWrap.append(el("button", {
          class: "search-result-item",
          onClick: () => { location.hash = "#/tool/" + t.id; input.value = ""; closeResults(); },
        },
          el("span", { class: "tool-icon " + t.color, style: "width:28px;height:28px", html: icon(t.icon) }),
          el("span", null, t.title))));
      }
      if (recentHits.length) {
        resultsWrap.append(el("div", { class: "group-label" }, "Son Kullanılanlar"));
        recentHits.forEach((r) => resultsWrap.append(el("button", {
          class: "search-result-item", onClick: () => { NATIVE.openPath(r.path); closeResults(); },
        }, el("span", { html: icon("file") }), el("span", null, r.name))));
      }
      resultsWrap.style.display = "block";
    }

    input.addEventListener("input", () => doSearch(input.value));
    input.addEventListener("keydown", (e) => {
      const items = [...resultsWrap.querySelectorAll(".search-result-item")];
      if (e.key === "Escape") { input.value = ""; closeResults(); input.blur(); }
      else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!items.length) return;
        focusIndex = (focusIndex + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        items.forEach((n, i) => n.classList.toggle("focused", i === focusIndex));
      } else if (e.key === "Enter" && focusIndex >= 0 && items[focusIndex]) {
        items[focusIndex].click();
      }
    });
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".search-wrap")) closeResults();
    });
  }

  /* ---------- Klavye kısayolları (§56) ---------- */
  function setupShortcuts() {
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        document.getElementById("search-input").focus();
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "o") {
        e.preventDefault();
        const zone = document.querySelector(".upload-zone");
        if (zone) zone.click();
      }
    });
  }

  /* ---------- Global drag overlay (§53) ----------
     Kaplama iki nedenle ekranda takılı kalabiliyordu:
     - UploadZone kendi drop'unda stopPropagation çağırıyor, belge seviyesindeki
       temizlik hiç çalışmıyordu  → temizlik artık capture aşamasında.
     - Sürükleme pencere dışında biterse (başka uygulamaya bırakma, Esc)
       dragleave gelmiyordu       → nöbetçi zamanlayıcı ekledik; dragover
       sürükleme sürdükçe düzenli tetiklendiği için zamanlayıcı hep tazelenir. */
  function setupGlobalDrag() {
    let overlay = null;
    let watchdog = null;

    function show() {
      if (!overlay) {
        overlay = el("div", { class: "drop-overlay" }, "Dosyalarınızı buraya bırakın");
        document.body.append(overlay);
      }
      clearTimeout(watchdog);
      watchdog = setTimeout(hide, 1200);
    }
    function hide() {
      clearTimeout(watchdog);
      watchdog = null;
      if (overlay) { overlay.remove(); overlay = null; }
    }
    window.hideDropOverlay = hide;

    const hasFiles = (e) => !!e.dataTransfer && [...e.dataTransfer.types].includes("Files");

    document.addEventListener("dragover", (e) => {
      if (!hasFiles(e)) return;   // sayfa/dosya sıralama sürüklemeleri kendi hedeflerinde
      e.preventDefault();         // preventDefault olmadan drop hiç tetiklenmez
      show();
    });
    // Pencereden çıkışta relatedTarget null olur; içeride öğeler arası geçiş değil
    document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) hide(); });
    document.addEventListener("drop", hide, true);
    window.addEventListener("blur", hide);

    document.addEventListener("drop", async (e) => {
      if (e.defaultPrevented) return;   // bir bileşen zaten devraldı
      e.preventDefault();
      const status = toast("Dosyalar hazırlanıyor…", "info", { sticky: true });
      let paths = [];
      try {
        paths = await resolveDropFiles(e, (msg) => status.update(msg));
      } finally {
        status.close();
      }
      if (!paths.length) return;
      if (window.currentDropTarget) window.currentDropTarget(paths);
      else {
        window.stashFiles(paths);
        toast(paths.length + " dosya hazır — bir araç seçin.", "info");
        location.hash = "#/tools";
      }
    });
  }

  /* ---------- Kısayollar ----------
     Uygulama zip'ten açılıp çalıştırıldığı için kısayolu kendisi oluşturur.
     İlk açılışta bir kez sorulur; sonrasında Ayarlar > Kısayollar'dan yönetilir. */
  window.applyShortcuts = async function (desired) {
    try {
      const res = await API.saveShortcuts(desired);
      const errs = res.errors ? Object.values(res.errors) : [];
      if (errs.length) toast(errs[0], "error");
      else if (Object.values(desired).some(Boolean)) toast("Kısayol oluşturuldu.", "success");
      else toast("Kısayol kaldırıldı.", "success");
      return res;
    } catch (err) {
      toast(err.detail ? err.detail.message : "Kısayol oluşturulamadı.", "error");
      return null;
    }
  };

  async function offerShortcutOnce() {
    if (AppState.settings.shortcut_prompted) return;
    let status;
    try {
      status = await API.shortcuts();
    } catch (_) {
      return;  // durum okunamadıysa sormadan geç, bir dahaki açılışta yeniden denenir
    }
    const markPrompted = async () => {
      try {
        AppState.settings = await API.saveSettings({ shortcut_prompted: true });
      } catch (_) { /* yazılamazsa bir dahaki açılışta tekrar sorulur */ }
    };
    if (!status.supported) { markPrompted(); return; }
    if (status.desktop || status.start_menu) { markPrompted(); return; }

    const desktop = el("input", { type: "checkbox" });
    const startMenu = el("input", { type: "checkbox" });
    desktop.checked = true;
    startMenu.checked = true;
    showModal({
      title: "Kısayol oluşturulsun mu?",
      body: el("div", { class: "options-panel" },
        el("p", { style: "color:var(--text-secondary);line-height:1.6" },
          "PDF Master Pro'yu her seferinde klasörden aramak yerine tek tıkla açabilirsiniz."),
        el("div", { style: "display:flex;flex-direction:column;gap:10px" },
          el("label", { class: "check-row" }, desktop, el("span", null, "Masaüstüne ekle")),
          el("label", { class: "check-row" }, startMenu, el("span", null, "Başlat menüsüne ekle")))),
      actions: [
        { label: "Şimdi Değil", variant: "btn-ghost" },
        { label: "Kısayol Oluştur", variant: "btn-primary", onClick: () => {
            if (!desktop.checked && !startMenu.checked) return;
            applyShortcuts({ desktop: desktop.checked, start_menu: startMenu.checked });
          } },
      ],
      onClose: markPrompted,
    });
  }

  /* ---------- Tema düğmesi ---------- */
  function setupThemeToggle() {
    const btn = document.getElementById("theme-toggle");
    function refreshIcon() {
      const dark = document.documentElement.getAttribute("data-theme") === "dark";
      btn.innerHTML = icon(dark ? "sun" : "moon");
    }
    btn.addEventListener("click", async () => {
      const dark = document.documentElement.getAttribute("data-theme") === "dark";
      const next = dark ? "light" : "dark";
      applyTheme(next);
      refreshIcon();
      AppState.settings = await API.saveSettings({ theme: next });
    });
    refreshIcon();
  }

  /* ---------- Başlatma ---------- */
  async function boot() {
    try {
      const [toolsRes, settingsRes] = await Promise.all([API.tools(), API.settings()]);
      AppState.tools = toolsRes.tools;
      AppState.categories = toolsRes.categories;
      AppState.previewExts = toolsRes.preview_exts || [];
      AppState.settings = settingsRes;
    } catch (err) {
      document.body.innerHTML =
        "<div style='padding:40px;font-family:sans-serif'>Yerel sunucuya bağlanılamadı. Uygulamayı yeniden başlatın.</div>";
      return;
    }
    applyTheme(AppState.settings.theme || "system");
    setupThemeToggle();
    setupSearch();
    setupShortcuts();
    setupGlobalDrag();
    renderPage();
    offerShortcutOnce();
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
