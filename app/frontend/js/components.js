/* Ortak bileşenler — tasarım kuralı §64: aynı davranış her yerde aynı component.
   el(): küçük DOM yardımcıcısı; tüm bileşenler bunu kullanır. */
(function () {
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (k === "class") node.className = v;
        else if (k === "html") node.innerHTML = v;
        else if (k.startsWith("on") && typeof v === "function")
          node.addEventListener(k.slice(2).toLowerCase(), v);
        else if (k === "dataset") Object.assign(node.dataset, v);
        else if (v !== null && v !== undefined) node.setAttribute(k, v);
      }
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child.nodeType ? child : document.createTextNode(child));
    }
    return node;
  }
  window.el = el;

  window.formatSize = function (bytes) {
    if (!bytes && bytes !== 0) return "";
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    if (bytes < 1024 ** 3) return (bytes / 1024 ** 2).toFixed(1) + " MB";
    return (bytes / 1024 ** 3).toFixed(2) + " GB";
  };

  window.timeAgo = function (ts) {
    if (!ts) return "";
    const diff = (Date.now() / 1000 - ts) / 60;
    if (diff < 1) return "az önce";
    if (diff < 60) return Math.floor(diff) + " dk önce";
    if (diff < 1440) return Math.floor(diff / 60) + " saat önce";
    if (diff < 2880) return "Dün";
    return Math.floor(diff / 1440) + " gün önce";
  };

  /* ---------- Toast (§38) ---------- */
  const toastWrap = el("div", { class: "toast-wrap", role: "status", "aria-live": "polite" });
  document.addEventListener("DOMContentLoaded", () => document.body.append(toastWrap));
  const toastIcon = (type) =>
    type === "success" ? "check" : type === "error" ? "alert" : "info";

  /* Uzun süren işler (sürükle-bırak aktarımı gibi) için: sticky verildiğinde
     toast kendiliğinden kapanmaz, dönen tutamaçla güncellenip kapatılır. */
  window.toast = function (message, type, opts) {
    const iconSpan = el("span", { html: icon(toastIcon(type)) });
    const textSpan = el("span", null, message);
    const node = el("div", { class: `toast ${type || "info"}` }, iconSpan, textSpan);
    toastWrap.append(node);
    let timers = [];
    const autoClose = () => {
      timers.push(setTimeout(() => {
        node.style.opacity = "0";
        node.style.transition = "opacity 300ms";
      }, 3600));
      timers.push(setTimeout(() => node.remove(), 4000));
    };
    if (!opts || !opts.sticky) autoClose();
    return {
      update(msg, nextType) {
        textSpan.textContent = msg;
        if (nextType) {
          node.className = `toast ${nextType}`;
          iconSpan.innerHTML = icon(toastIcon(nextType));
        }
      },
      close(fade) {
        timers.forEach(clearTimeout);
        timers = [];
        if (fade) autoClose();
        else node.remove();
      },
    };
  };

  /* ---------- Modal (§36) ---------- */
  window.showModal = function ({ title, body, actions, onClose, className }) {
    const close = () => { backdrop.remove(); document.removeEventListener("keydown", esc); onClose && onClose(); };
    const esc = (e) => { if (e.key === "Escape") close(); };
    const backdrop = el("div", { class: "modal-backdrop", onClick: (e) => { if (e.target === backdrop) close(); } },
      el("div", { class: "modal" + (className ? " " + className : ""), role: "dialog", "aria-modal": "true", "aria-label": title },
        el("div", { class: "modal-head" },
          el("span", null, title),
          el("button", { class: "icon-btn", "aria-label": "Kapat", onClick: close, html: icon("x") })),
        el("div", { class: "modal-body" }, body),
        actions && actions.length
          ? el("div", { class: "modal-foot" }, actions.map((a) =>
              el("button", {
                class: `btn ${a.variant || "btn-secondary"}`,
                onClick: () => { const r = a.onClick && a.onClick(); if (r !== false) close(); },
              }, a.label)))
          : null));
    document.addEventListener("keydown", esc);
    document.body.append(backdrop);
    return { close };
  };

  /* Parola isteme modalı — şifreli PDF algılandığında (şartname §4.2) */
  window.askPassword = function (fileName) {
    return new Promise((resolve) => {
      let value = null;
      const input = el("input", { type: "password", placeholder: "PDF parolası", "aria-label": "PDF parolası" });
      const modal = showModal({
        title: "Parola korumalı PDF",
        body: el("div", { class: "field" },
          el("label", null, `"${fileName}" parola korumalı. Devam etmek için parolayı girin.`),
          input),
        actions: [
          { label: "İptal", variant: "btn-ghost" },
          { label: "Devam Et", variant: "btn-primary", onClick: () => { value = input.value; } },
        ],
        onClose: () => resolve(value),
      });
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { value = input.value; modal.close(); }
      });
      setTimeout(() => input.focus(), 60);
    });
  };

  /* ---------- Upload Zone (§25) ----------
     Dosya eklendikten sonra da görünür kalır (compact): "Dosya Seç" düğmesi ve
     bırakma alanı kaybolmaz, yalnızca küçülür — kullanıcı ikinci dosyayı nasıl
     ekleyeceğini aramak zorunda kalmasın. */
  window.UploadZone = function ({ accept, multiple, onFiles, compact, acceptHint }) {
    const acceptLabel = acceptHint ||
      (accept || [".pdf"]).map((e) => e.replace(".", "").toUpperCase()).join(", ");
    const titleText = compact
      ? (multiple === false ? "Dosyayı değiştir: sürükleyin veya seçin"
                            : "Dosya ekle: sürükleyin veya seçin")
      : "Dosyaları buraya sürükleyin";
    const statusNode = el("div", { class: "up-status", style: "display:none" });
    const pickBtn = el("button",
      { class: "btn btn-secondary" + (compact ? " btn-sm" : ""), type: "button" }, "Dosya Seç");
    const zone = el("div", {
      class: "upload-zone" + (compact ? " compact" : ""),
      role: "button", tabindex: "0",
      "aria-label": "Dosya ekle: tıklayın veya sürükleyip bırakın",
    },
      el("div", { class: "up-icon", html: icon("upload") }),
      el("div", { class: "up-text" },
        el("div", { class: "title" }, titleText),
        compact ? null : el("div", { class: "or" }, "veya"),
        statusNode),
      pickBtn,
      el("div", { class: "hint" }, acceptLabel));

    let busy = false;
    function setBusy(on, message) {
      busy = on;
      zone.classList.toggle("busy", on);
      zone.setAttribute("aria-busy", on ? "true" : "false");
      pickBtn.disabled = on ? "true" : null;
      statusNode.style.display = on ? "" : "none";
      statusNode.textContent = message || "";
    }

    async function pick() {
      if (busy) return;
      const paths = await NATIVE.openFiles(accept, multiple);
      if (paths.length) onFiles(paths);
    }
    zone.addEventListener("click", pick);
    zone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); }
    });
    zone.addEventListener("dragover", (e) => {
      if (busy) return;
      e.preventDefault();
      zone.classList.add("dragover");
    });
    /* Alt öğelerin üzerine geçmek de dragleave üretir; imleç gerçekten alandan
       çıkmadıysa vurgu sönmemeli. */
    zone.addEventListener("dragleave", (e) => {
      if (!zone.contains(e.relatedTarget)) zone.classList.remove("dragover");
    });
    zone.addEventListener("drop", async (e) => {
      e.preventDefault(); e.stopPropagation();
      zone.classList.remove("dragover");
      if (busy) return;
      setBusy(true, "Dosyalar hazırlanıyor…");
      try {
        const paths = await resolveDropFiles(e, (msg) => setBusy(true, msg));
        if (paths.length) onFiles(paths);
      } finally {
        setBusy(false);
      }
    });
    return zone;
  };

  /* ---------- Bırakılan dosyaların gerçek disk yolu ----------
     pywebview 6 / WebView2 bırakılan File nesnesine disk yolunu koymaz (eski
     sürümlerde 'pywebviewFullPath' vardı). Yol gelmediğinde dosyanın içeriği
     yerel sunucuya aktarılır; sunucu geçici klasöre yazıp gerçek yolu döndürür.
     Böylece sürükle-bırak Word, Excel, görsel, PDF — her türde çalışır ve
     tarayıcı geliştirme modunda da bozulmaz.

     onStatus(mesaj): uzun aktarımlarda arayüze ilerleme bildirir. */
  window.resolveDropFiles = async function (e, onStatus) {
    const dt = e.dataTransfer;
    if (!dt) return [];
    /* dataTransfer olay bittiğinde geçersizleşir: her şey önce senkron okunur. */
    const files = dt.files ? [...dt.files] : [];
    const folderNames = new Set();
    for (const item of dt.items ? [...dt.items] : []) {
      if (item.kind !== "file" || !item.webkitGetAsEntry) continue;
      const entry = item.webkitGetAsEntry();
      if (entry && entry.isDirectory) folderNames.add(entry.name);
    }

    const paths = [];
    const pending = [];
    for (const f of files) {
      if (folderNames.has(f.name)) continue;
      if (f.pywebviewFullPath) paths.push(f.pywebviewFullPath);   // eski pywebview: kopyalama yok
      else pending.push(f);
    }
    if (folderNames.size) {
      toast(`Klasör eklenemez (${[...folderNames][0]}). İçindeki dosyaları bırakın.`, "error");
    }
    if (!files.length) {
      if (!folderNames.size) toast("Bırakılan öğe bir dosya değil.", "error");
      return paths;
    }

    for (let i = 0; i < pending.length; i++) {
      const f = pending[i];
      const label = pending.length > 1 ? `(${i + 1}/${pending.length}) ${f.name}` : f.name;
      onStatus && onStatus(`${label} hazırlanıyor…`);
      try {
        const res = await API.uploadDropped(f, (ratio) => {
          if (onStatus && f.size > 8 * 1024 * 1024) {
            onStatus(`${label} hazırlanıyor… %${Math.round(ratio * 100)}`);
          }
        });
        paths.push(res.path);
      } catch (err) {
        toast(err.detail ? err.detail.message : `${f.name} eklenemedi.`, "error");
      }
    }
    return paths;
  };

  /* ---------- Önizleme altyapısı ----------
     Kural: kullanıcı dosyayı adından değil görüntüsünden tanır. PDF'lerde ilk
     sayfa kapak olarak, görsellerde görselin kendisi gösterilir. Aynı bileşen
     tüm araçlarda kullanılır (tasarım §64). */
  const DEFAULT_PREVIEW_EXTS =
    [".pdf", ".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif", ".bmp", ".gif"];

  window.canPreview = function (path) {
    const exts = (window.AppState && AppState.previewExts) || DEFAULT_PREVIEW_EXTS;
    const lower = String(path || "").toLowerCase();
    return exts.some((e) => lower.endsWith(e));
  };

  window.fileExt = function (path) {
    return (String(path || "").split(".").pop() || "").toUpperCase().slice(0, 4);
  };

  /* Kilitli PDF'in içeriği çizilemez; önizleme yerine kilit rozeti gösterilir. */
  function previewBlocked(file) {
    return !!(file.needsPassword && !file.password);
  }

  /* Thumbnail kutusu: yüklenene kadar iskelet, başarısızsa uzantı rozetine düşer. */
  window.FileThumb = function (file, opts) {
    const { width, page, className } = opts || {};
    const box = el("div", { class: "thumb-box" + (className ? " " + className : "") });
    if (previewBlocked(file)) {
      box.classList.add("no-preview");
      box.append(el("div", { class: "ext-badge lock", html: icon("lock") }));
      return box;
    }
    if (!canPreview(file.path)) {
      box.classList.add("no-preview");
      box.append(el("div", { class: "ext-badge" }, fileExt(file.path)));
      return box;
    }
    box.classList.add("loading");
    const img = el("img", {
      alt: file.name + " önizlemesi", loading: "lazy", decoding: "async", draggable: "false",
    });
    img.addEventListener("load", () => box.classList.remove("loading"));
    img.addEventListener("error", () => {
      box.classList.remove("loading");
      box.classList.add("no-preview");
      img.remove();
      box.append(el("div", { class: "ext-badge" }, fileExt(file.path)));
    });
    img.src = API.thumbUrl(file.path, page || 0, width || 160, file.password);
    box.append(img);
    return box;
  };

  /* Büyük önizleme: çok sayfalı PDF'lerde ok tuşlarıyla sayfa gezinme. */
  window.showFilePreview = function (file) {
    const total = Math.max(1, file.pageCount || 1);
    let page = 0;
    const img = el("img", { class: "preview-img", alt: file.name, draggable: "false" });
    const counter = el("span", { class: "preview-counter" });
    const prev = el("button", { class: "icon-btn", title: "Önceki sayfa", "aria-label": "Önceki sayfa", html: icon("chevronLeft") });
    const next = el("button", { class: "icon-btn", title: "Sonraki sayfa", "aria-label": "Sonraki sayfa", html: icon("chevronRight") });

    function show() {
      img.src = API.thumbUrl(file.path, page, 900, file.password);
      counter.textContent = `${page + 1} / ${total}`;
      prev.disabled = page === 0;
      next.disabled = page >= total - 1;
    }
    prev.addEventListener("click", () => { if (page > 0) { page--; show(); } });
    next.addEventListener("click", () => { if (page < total - 1) { page++; show(); } });
    show();

    const keys = (e) => {
      if (e.key === "ArrowLeft") { e.preventDefault(); prev.click(); }
      if (e.key === "ArrowRight") { e.preventDefault(); next.click(); }
    };
    if (total > 1) document.addEventListener("keydown", keys);

    return showModal({
      title: file.name,
      className: "modal-wide",
      body: el("div", { class: "preview-body" },
        el("div", { class: "preview-stage" }, img),
        total > 1 ? el("div", { class: "preview-nav" }, prev, counter, next) : null),
      actions: [{ label: "Kapat", variant: "btn-secondary" }],
      onClose: () => document.removeEventListener("keydown", keys),
    });
  };

  /* ---------- File Queue (§26) — önizlemeli ızgara + liste, sürükle-bırak sıralama ---------- */
  const QUEUE_VIEW_KEY = "pmp.queue-view";
  const QUEUE_SORTS = [
    { value: "manual", label: "Elle sıralama" },
    { value: "name-asc", label: "Ad (A → Z)" },
    { value: "name-desc", label: "Ad (Z → A)" },
    { value: "date-asc", label: "Tarih (eski → yeni)" },
    { value: "date-desc", label: "Tarih (yeni → eski)" },
    { value: "size-asc", label: "Boyut (küçük → büyük)" },
    { value: "size-desc", label: "Boyut (büyük → küçük)" },
  ];
  /* numeric:true — "sayfa2" < "sayfa10" doğal sıralaması (taranmış sayfa setleri için) */
  const nameCollator = new Intl.Collator("tr", { numeric: true, sensitivity: "base" });

  function storedView() {
    try { return localStorage.getItem(QUEUE_VIEW_KEY) || ""; } catch (_) { return ""; }
  }
  function storeView(v) {
    try { localStorage.setItem(QUEUE_VIEW_KEY, v); } catch (_) { /* depolama kapalı */ }
  }

  window.FileQueue = function ({ files, onChange, reorderable }) {
    const wrap = el("div", { class: "file-queue" });
    let view = storedView();
    let sortMode = "manual";

    /* Görünüm seçilmemişse: önizlenebilir dosya varsa ızgara, yoksa liste. */
    function effectiveView() {
      if (view === "list" || view === "grid") return view;
      return files.some((f) => canPreview(f.path)) ? "grid" : "list";
    }

    function emit(reason) {
      if (onChange) onChange(reason);
      else render();
    }

    function move(from, to) {
      if (from === to || from < 0 || to < 0 || from >= files.length || to >= files.length) return;
      const [moved] = files.splice(from, 1);
      files.splice(to, 0, moved);
      sortMode = "manual";
      emit("reorder");
    }

    function applySort() {
      if (sortMode === "manual") { render(); return; }
      const [key, dir] = sortMode.split("-");
      const sign = dir === "desc" ? -1 : 1;
      files.sort((a, b) => {
        if (key === "name") return sign * nameCollator.compare(a.name || "", b.name || "");
        if (key === "date") return sign * ((a.mtime || 0) - (b.mtime || 0));
        return sign * ((a.size || 0) - (b.size || 0));
      });
      emit("reorder");
    }

    function setView(v) { view = v; storeView(v); render(); }

    function thumbFor(file, width, sizeClass) {
      const thumb = FileThumb(file, { width, className: sizeClass });
      if (canPreview(file.path) && !previewBlocked(file)) {
        thumb.classList.add("clickable");
        thumb.setAttribute("role", "button");
        thumb.setAttribute("tabindex", "0");
        thumb.setAttribute("title", "Büyük önizleme");
        thumb.setAttribute("aria-label", file.name + " önizlemesini büyüt");
        thumb.addEventListener("click", (e) => { e.stopPropagation(); showFilePreview(file); });
        thumb.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showFilePreview(file); }
        });
      }
      return thumb;
    }

    function metaNode(f) {
      return el("div", { class: "size" },
        formatSize(f.size),
        f.pageCount ? ` · ${f.pageCount} sayfa` : "",
        f.dims ? ` · ${f.dims}` : "",
        previewBlocked(f)
          ? el("span", { class: "lock-note" }, " · ", el("span", { html: icon("lock") }), " parola gerekli")
          : "");
    }

    function moveButtons(i, axis) {
      if (!reorderable) return [];
      const back = axis === "horizontal" ? "chevronLeft" : "arrowUp";
      const fwd = axis === "horizontal" ? "chevronRight" : "arrowDown";
      return [
        el("button", {
          class: "icon-btn", title: "Sırada öne al", "aria-label": "Sırada öne al", html: icon(back),
          disabled: i === 0 ? "true" : null,
          onClick: (e) => { e.stopPropagation(); move(i, i - 1); },
        }),
        el("button", {
          class: "icon-btn", title: "Sırada geriye al", "aria-label": "Sırada geriye al", html: icon(fwd),
          disabled: i === files.length - 1 ? "true" : null,
          onClick: (e) => { e.stopPropagation(); move(i, i + 1); },
        }),
      ];
    }

    function removeButton(i) {
      return el("button", {
        class: "icon-btn", title: "Kaldır", "aria-label": "Kaldır", html: icon("trash"),
        onClick: (e) => { e.stopPropagation(); files.splice(i, 1); emit("remove"); },
      });
    }

    function attachDrag(node, i) {
      node.addEventListener("dragstart", (e) => {
        e.dataTransfer.setData("text/x-queue-index", String(i));
        e.dataTransfer.effectAllowed = "move";
        node.classList.add("dragging");
      });
      node.addEventListener("dragend", () => node.classList.remove("dragging"));
      node.addEventListener("dragover", (e) => {
        if (e.dataTransfer.types.includes("text/x-queue-index")) {
          e.preventDefault();
          node.classList.add("dragover");
        }
      });
      node.addEventListener("dragleave", () => node.classList.remove("dragover"));
      node.addEventListener("drop", (e) => {
        node.classList.remove("dragover");
        const from = parseInt(e.dataTransfer.getData("text/x-queue-index"), 10);
        if (Number.isInteger(from) && from !== i) {
          e.preventDefault(); e.stopPropagation();
          move(from, i);
        }
      });
    }

    function rowNode(f, i) {
      const node = el("div", { class: "file-row", draggable: reorderable ? "true" : "false" },
        reorderable ? el("span", { class: "order-no" }, String(i + 1)) : null,
        thumbFor(f, 96, "thumb-sm"),
        el("div", { class: "meta" },
          el("div", { class: "name", title: f.path }, f.name),
          metaNode(f)),
        el("div", { class: "actions" }, moveButtons(i, "vertical"), removeButton(i)));
      if (reorderable) attachDrag(node, i);
      return node;
    }

    function cardNode(f, i) {
      const node = el("div", { class: "file-card", draggable: reorderable ? "true" : "false" },
        el("div", { class: "card-thumb" },
          thumbFor(f, 260, "thumb-lg"),
          el("span", { class: "order-badge" }, String(i + 1)),
          el("div", { class: "card-overlay" }, moveButtons(i, "horizontal"), removeButton(i))),
        el("div", { class: "card-meta" },
          el("div", { class: "name", title: f.path }, f.name),
          metaNode(f)));
      if (reorderable) attachDrag(node, i);
      return node;
    }

    function headerNode(mode) {
      const tools = el("div", { class: "queue-tools" });
      if (reorderable && files.length > 1) {
        const select = el("select", {
          class: "queue-sort", "aria-label": "Dosyaları sırala", title: "Dosyaları sırala",
        }, QUEUE_SORTS.map((s) =>
          el("option", { value: s.value, selected: s.value === sortMode ? "true" : null }, s.label)));
        select.addEventListener("change", () => { sortMode = select.value; applySort(); });
        tools.append(select, el("button", {
          class: "icon-btn", title: "Sırayı ters çevir", "aria-label": "Sırayı ters çevir",
          html: icon("sort"),
          onClick: () => { files.reverse(); sortMode = "manual"; emit("reorder"); },
        }));
      }
      tools.append(el("div", { class: "seg seg-sm", role: "group", "aria-label": "Görünüm" },
        el("button", {
          class: mode === "grid" ? "active" : "", html: icon("gallery"),
          title: "Önizlemeli görünüm", "aria-label": "Önizlemeli görünüm",
          "aria-pressed": mode === "grid" ? "true" : "false",
          onClick: () => setView("grid"),
        }),
        el("button", {
          class: mode === "list" ? "active" : "", html: icon("list"),
          title: "Liste görünümü", "aria-label": "Liste görünümü",
          "aria-pressed": mode === "list" ? "true" : "false",
          onClick: () => setView("list"),
        })));

      return el("div", { class: "file-queue-header" },
        el("span", null, "Dosyalar"),
        el("span", { class: "count" }, files.length + " dosya"),
        reorderable && files.length > 1
          ? el("span", { class: "hint-inline" }, "sürükleyerek sıralayın")
          : null,
        el("span", { class: "grow" }),
        tools);
    }

    function render() {
      wrap.innerHTML = "";
      const mode = effectiveView();
      wrap.classList.toggle("is-grid", mode === "grid");
      wrap.append(headerNode(mode));
      wrap.append(mode === "grid"
        ? el("div", { class: "file-grid" }, files.map(cardNode))
        : el("div", { class: "file-list" }, files.map(rowNode)));
    }

    render();
    wrap.refresh = render;
    return wrap;
  };

  /* ---------- Options Form — registry şemasından üretilir ---------- */
  window.OptionsForm = function ({ options, values }) {
    const wrap = el("div", { class: "options-panel" });
    const fieldNodes = {};

    function visible(opt) {
      if (!opt.show_if) return true;
      return Object.entries(opt.show_if).every(([k, v]) => String(values[k]) === String(v));
    }
    function refreshVisibility() {
      for (const opt of options) {
        const node = fieldNodes[opt.name];
        if (node) node.style.display = visible(opt) ? "" : "none";
      }
    }

    for (const opt of options) {
      if (values[opt.name] === undefined && opt.default !== undefined && opt.default !== null)
        values[opt.name] = opt.default;
      if (opt.type === "hidden") continue;
      let field;
      const set = (v) => { values[opt.name] = v; refreshVisibility(); };

      if (opt.type === "select") {
        const select = el("select", { "aria-label": opt.label },
          (opt.choices || []).map((c) =>
            el("option", { value: c.value, selected: String(values[opt.name]) === String(c.value) ? "true" : null }, c.label)));
        select.addEventListener("change", () => {
          const choice = (opt.choices || []).find((c) => String(c.value) === select.value);
          set(choice ? choice.value : select.value);
        });
        field = el("div", { class: "field" }, el("label", null, opt.label), select);
      } else if (opt.type === "checkbox") {
        const input = el("input", { type: "checkbox" });
        input.checked = !!values[opt.name];
        input.addEventListener("change", () => set(input.checked));
        field = el("label", { class: "check-row" }, input, el("span", null, opt.label));
      } else if (opt.type === "multicheck") {
        const boxes = (opt.choices || []).map((c) => {
          const input = el("input", { type: "checkbox" });
          input.checked = (values[opt.name] || []).includes(c.value);
          input.addEventListener("change", () => {
            const cur = new Set(values[opt.name] || []);
            input.checked ? cur.add(c.value) : cur.delete(c.value);
            set([...cur]);
          });
          return el("label", { class: "check-row" }, input, el("span", null, c.label));
        });
        field = el("div", { class: "field" }, el("label", null, opt.label),
          el("div", { style: "display:flex;flex-direction:column;gap:8px" }, boxes));
      } else if (opt.type === "textarea") {
        const input = el("textarea", { placeholder: opt.placeholder || "", "aria-label": opt.label });
        input.value = values[opt.name] || "";
        input.addEventListener("input", () => set(input.value));
        field = el("div", { class: "field" }, el("label", null, opt.label), input);
      } else if (opt.type === "file") {
        const input = el("input", { type: "text", readonly: "true", placeholder: "Dosya seçilmedi", "aria-label": opt.label });
        input.value = values[opt.name] || "";
        const btn = el("button", { class: "btn btn-secondary btn-sm", type: "button", onClick: async () => {
          const paths = await NATIVE.openFiles(opt.accept, false);
          if (paths.length) { input.value = paths[0]; set(paths[0]); }
        }}, "Seç");
        field = el("div", { class: "field" }, el("label", null, opt.label),
          el("div", { class: "file-pick-row" }, input, btn));
      } else if (opt.type === "color") {
        const input = el("input", { type: "color", value: values[opt.name] || "#E53935", "aria-label": opt.label });
        input.addEventListener("input", () => set(input.value));
        field = el("div", { class: "field" }, el("label", null, opt.label), input);
      } else {
        const input = el("input", {
          type: opt.type === "password" ? "password" : opt.type === "number" ? "number" : "text",
          placeholder: opt.placeholder || "",
          "aria-label": opt.label,
          min: opt.min !== undefined ? opt.min : null,
          max: opt.max !== undefined ? opt.max : null,
          step: opt.step !== undefined ? opt.step : null,
        });
        input.value = values[opt.name] !== undefined ? values[opt.name] : "";
        input.addEventListener("input", () => {
          set(opt.type === "number" ? (input.value === "" ? "" : Number(input.value)) : input.value);
        });
        field = el("div", { class: "field" }, el("label", null, opt.label), input);
      }
      fieldNodes[opt.name] = field;
      wrap.append(field);
    }
    refreshVisibility();
    return wrap;
  };

  /* ---------- Processing (§29) ---------- */
  window.ProcessingView = function ({ onPause, onResume, onCancel }) {
    const fill = el("div", { class: "progress-fill", style: "width:2%" });
    const pct = el("div", { class: "progress-pct" }, "0%");
    const msg = el("div", { class: "msg" }, "Hazırlanıyor…");
    let paused = false;
    const pauseBtn = el("button", { class: "btn btn-secondary", onClick: () => {
      paused = !paused;
      pauseBtn.innerHTML = paused ? icon("play") + "<span>Devam Et</span>" : icon("pause") + "<span>Duraklat</span>";
      paused ? onPause() : onResume();
    }, html: icon("pause") + "<span>Duraklat</span>" });
    const view = el("div", { class: "processing panel" },
      el("h2", null, "PDF işleniyor"),
      el("div", { class: "progress-track", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100" }, fill),
      pct, msg,
      el("div", { class: "action-bar" },
        pauseBtn,
        el("button", { class: "btn btn-ghost", onClick: onCancel }, "İptal")));
    view.update = (job) => {
      const p = Math.round((job.progress || 0) * 100);
      fill.style.width = Math.max(2, p) + "%";
      pct.textContent = p + "%";
      msg.textContent = job.status === "paused" ? "Duraklatıldı" : (job.progress_message || "");
      view.querySelector(".progress-track").setAttribute("aria-valuenow", p);
    };
    return view;
  };

  /* ---------- Result (§31) ---------- */
  window.saveAs = async function (path) {
    const name = path.split(/[\\/]/).pop();
    const dest = await NATIVE.saveFile(name);
    if (!dest) return;
    try {
      const res = await API.saveCopy(path, dest);
      toast("Kaydedildi: " + res.path, "success");
    } catch (err) {
      toast(err.detail ? err.detail.message : "Kaydedilemedi.", "error");
    }
  };

  window.ResultView = function ({ job, onAgain }) {
    const outputs = (job.result && job.result.outputs) || [];
    const skipped = (job.result && job.result.skipped) || [];
    const extra = job.result && job.result.message ? job.result.message : "";
    const list = el("div", { class: "out-list" });
    outputs.forEach(async (path) => {
      const name = path.split(/[\\/]/).pop();
      const outFile = { name, path };
      // Çıktı da adıyla değil görüntüsüyle sunulur; tıklayınca büyük önizleme açılır.
      const thumb = FileThumb(outFile, { width: 96, className: "thumb-xs" });
      if (canPreview(path)) {
        thumb.classList.add("clickable");
        thumb.setAttribute("role", "button");
        thumb.setAttribute("tabindex", "0");
        thumb.setAttribute("title", "Büyük önizleme");
        thumb.setAttribute("aria-label", name + " önizlemesini büyüt");
        const open = () => showFilePreview(outFile);
        thumb.addEventListener("click", open);
        thumb.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); }
        });
      }
      const row = el("div", { class: "out-item" },
        thumb,
        el("span", { class: "name" }, name),
        el("span", { class: "size" }, ""),
        el("button", { class: "btn btn-secondary btn-sm", onClick: () => NATIVE.openPath(path) }, "Aç"),
        el("button", {
          class: "icon-btn", title: "Farklı Kaydet", "aria-label": "Farklı Kaydet",
          html: icon("save"), onClick: () => saveAs(path),
        }),
        el("button", {
          class: "icon-btn", title: "Klasörde Göster", "aria-label": "Klasörde Göster",
          html: icon("folder"), onClick: () => NATIVE.showInFolder(path),
        }));
      list.append(row);
      try {
        const info = await API.fileInfo(path);
        outFile.size = info.size;
        row.querySelector(".size").textContent = formatSize(info.size);
      } catch (_) { /* boyut gösterilemedi */ }
      if (canPreview(path)) {
        try {
          const media = await API.mediaInfo(path, "");
          outFile.pageCount = media.page_count || 1;
        } catch (_) { /* sayfa sayısı zorunlu değil */ }
      }
    });

    return el("div", { class: "result panel" },
      el("div", { class: "ok-icon", html: icon("check") }),
      el("h2", null, "İşlem tamamlandı"),
      extra ? el("p", { style: "color:var(--text-secondary)" }, extra) : null,
      outputs.length ? list : null,
      skipped.length
        ? el("div", { class: "warn-list" }, skipped.map((s) => el("div", null, "⚠ " + s)))
        : null,
      el("div", { class: "action-bar" },
        outputs.length ? el("button", { class: "btn btn-primary", onClick: () => NATIVE.openPath(outputs[0]) },
          el("span", { html: icon("open") }), "Dosyayı Aç") : null,
        outputs.length ? el("button", { class: "btn btn-secondary", onClick: () => saveAs(outputs[0]) },
          el("span", { html: icon("save") }), "Farklı Kaydet") : null,
        outputs.length ? el("button", { class: "btn btn-secondary", onClick: () => NATIVE.showInFolder(outputs[0]) }, "Klasörde Göster") : null,
        el("button", { class: "btn btn-ghost", onClick: onAgain }, "Tekrar İşle")));
  };

  /* ---------- Çıktı klasörü seçici — tüm araçlarda ortak ---------- */
  window.OutputDirPicker = function ({ values }) {
    const current = () => values.output_dir || (AppState.settings.output_dir || "");
    const input = el("input", {
      type: "text", readonly: "true", value: current(),
      "aria-label": "Çıktı klasörü", title: current(),
    });
    return el("div", { class: "field" },
      el("label", null, "Çıktı klasörü"),
      el("div", { class: "file-pick-row" },
        input,
        el("button", { class: "btn btn-secondary btn-sm", type: "button", onClick: async () => {
          const dir = await NATIVE.pickDirectory();
          if (dir) { values.output_dir = dir; input.value = dir; input.title = dir; }
        }}, "Değiştir")));
  };

  /* ---------- Error State (§35) ---------- */
  window.ErrorView = function ({ error, onRetry, onReset }) {
    const isDep = error && error.code === "missing_dependency";
    return el("div", { class: "error-state panel" },
      el("div", { class: "err-icon", html: icon("alert") }),
      el("h2", null, error && error.code === "cancelled" ? "İşlem iptal edildi" : "PDF işlenemedi"),
      el("p", null, (error && error.message) || "Bilinmeyen bir hata oluştu."),
      isDep && error.hint ? el("p", { style: "color:var(--info)" }, error.hint) : null,
      error && error.detail
        ? el("details", null, el("summary", null, "Teknik ayrıntılar"), el("pre", null, error.detail))
        : null,
      el("div", { class: "action-bar" },
        el("button", { class: "btn btn-primary", onClick: onRetry }, "Tekrar Dene"),
        el("button", { class: "btn btn-secondary", onClick: onReset }, "Farklı Dosya Seç")));
  };
})();
