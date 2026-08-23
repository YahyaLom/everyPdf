/* Sayfalar. Tüm araçlar ortak workspace pattern'ini kullanır (tasarım §23/§81). */
(function () {
  const Pages = {};
  window.Pages = Pages;

  /* ================= ANA SAYFA (§17) ================= */
  Pages.home = function (root) {
    const state = window.AppState;
    // Hızlı Araçlar: kullanıcının Ayarlar'daki seçimi; boşsa registry varsayılanı
    const chosen = (state.settings.quick_tools || [])
      .map((id) => state.tools.find((t) => t.id === id))
      .filter(Boolean);
    const quick = chosen.length ? chosen : state.tools.filter((t) => t.quick).slice(0, 8);

    const recentPanel = el("div", { class: "panel" }, el("h2", null, "Son Kullanılanlar"));
    const recents = (state.settings.recent_files || []).slice(0, 8);
    if (!recents.length) {
      recentPanel.append(el("div", { class: "empty-note" }, "Henüz işlem yapılmadı. Bir araç seçerek başlayın."));
    } else {
      const table = el("table", { class: "recent-table" },
        el("thead", null, el("tr", null,
          el("th", null, "Dosya"), el("th", null, "İşlem"),
          el("th", { class: "hide-mobile" }, "Boyut"), el("th", { class: "hide-mobile" }, "Son Kullanım"))),
        el("tbody", null, recents.map((r) =>
          el("tr", { class: "clickable", onClick: () => NATIVE.openPath(r.path) },
            el("td", null, el("span", { class: "fname" }, el("span", { html: icon("file") }), r.name)),
            el("td", { class: "muted" }, r.tool),
            el("td", { class: "muted hide-mobile" }, formatSize(r.size)),
            el("td", { class: "muted hide-mobile" }, timeAgo(r.ts))))));
      recentPanel.append(table);
    }

    root.append(
      el("div", { class: "hero" },
        el("h1", null, "Tüm PDF araçlarınız. %100 Yerel. Limitsiz."),
        el("p", null, "Hiçbir dosyanız sunuculara yüklenmez. Tüm işlemler bilgisayarınızda gerçekleşir.")),
      el("div", { class: "section-title" }, "Hızlı Araçlar"),
      el("div", { class: "tool-grid" }, quick.map(toolCard)),
      el("div", { class: "home-lower" },
        recentPanel,
        el("div", { class: "panel" },
          el("h2", null, "Dosya Ekle"),
          UploadZone({
            // Ana sayfa dosyayı bir araca taşır: bu yüzden yalnızca PDF değil,
            // araçların kabul ettiği her tür burada bırakılabilmeli.
            accept: window.allAcceptedExts(), multiple: true,
            acceptHint: "PDF, Word, Excel, PowerPoint, görsel, HTML/MD, UDF",
            onFiles: (paths) => { window.stashFiles(paths); location.hash = "#/tools"; },
          }))));
  };

  function toolCard(tool) {
    return el("button", { class: "tool-card", onClick: () => (location.hash = "#/tool/" + tool.id) },
      el("div", { class: "tool-icon " + tool.color, html: icon(tool.icon) }),
      el("h3", null, tool.title),
      el("p", null, tool.description));
  }

  /* ================= TÜM ARAÇLAR (§22) ================= */
  Pages.tools = function (root, params) {
    const state = window.AppState;
    root.append(el("div", { class: "page-header" },
      el("h1", null, "Tüm Araçlar"),
      el("div", { class: "sub" }, state.tools.length + " araç · tamamı çevrimdışı çalışır")));
    const filterCat = params && params.cat;
    for (const cat of state.categories) {
      if (filterCat && cat.id !== filterCat) continue;
      const tools = state.tools.filter((t) => t.category === cat.id);
      if (!tools.length) continue;
      root.append(
        el("div", { class: "section-title" }, cat.title),
        el("div", { class: "tool-grid" }, tools.map(toolCard)));
    }
  };

  /* ================= TOOL WORKSPACE (§23) ================= */
  Pages.tool = function (root, params) {
    const state = window.AppState;
    const tool = state.tools.find((t) => t.id === params.id);
    if (!tool) { root.append(el("p", null, "Araç bulunamadı.")); return; }
    if (tool.custom_ui === "organize") return organizeWorkspace(root, tool);

    const files = [];        // {name, path, size, password, needsPassword, pageCount}
    const values = {};       // options değerleri
    let phase = "setup";     // setup | processing | done | error
    let currentJob = null;
    let pollTimer = null;
    let lastError = null;

    const isFav = (state.settings.favorites || []).includes(tool.id);
    const favBtn = el("button", {
      class: "icon-btn", title: "Sık kullanılanlara ekle/çıkar", "aria-label": "Sık kullanılanlara ekle",
      html: icon(isFav ? "starFill" : "star"),
      style: isFav ? "color:var(--warning)" : "",
      onClick: async () => {
        const favs = new Set(state.settings.favorites || []);
        favs.has(tool.id) ? favs.delete(tool.id) : favs.add(tool.id);
        state.settings = await API.saveSettings({ favorites: [...favs] });
        window.renderSidebar();
        const now = favs.has(tool.id);
        favBtn.innerHTML = icon(now ? "starFill" : "star");
        favBtn.style.color = now ? "var(--warning)" : "";
      },
    });

    root.append(
      el("button", { class: "back-link", onClick: () => history.back() },
        el("span", { html: icon("chevronLeft") }), "Geri"),
      el("div", { class: "page-header", style: "display:flex;justify-content:space-between;align-items:flex-start" },
        el("div", null, el("h1", null, tool.title), el("div", { class: "sub" }, tool.description)),
        favBtn));

    const container = el("div");
    root.append(container);

    async function addFiles(paths) {
      if (!paths || !paths.length) return;
      if (phase === "processing") {
        toast("İşlem sürerken dosya eklenemez. Önce bitmesini bekleyin.", "error");
        return;
      }
      // Sonuç/hata ekranındayken eklenen dosya eskiden görünmüyordu: kuyruk
      // yalnızca "setup" aşamasında çiziliyor. Yeni dosya gelince kuruluma dön.
      if (phase !== "setup") { phase = "setup"; lastError = null; }
      for (const path of paths) {
        const okExt = tool.accept.some((e) => path.toLowerCase().endsWith(e));
        if (!okExt) { toast(`${path.split(/[\\/]/).pop()}: bu araç için desteklenmeyen biçim.`, "error"); continue; }
        if (files.some((f) => f.path === path)) continue;
        if (!tool.multiple && files.length) files.length = 0;
        const entry = { name: path.split(/[\\/]/).pop(), path, size: 0, password: "" };
        files.push(entry);
        refreshQueue();   // dosya bilgileri beklenmeden kuyrukta belirir
        try {
          const info = await API.fileInfo(path);
          entry.size = info.size;
          entry.mtime = info.mtime || 0;   // kuyrukta tarihe göre sıralama için
        } catch (_) { /* boyut okunamadı */ }
        if (path.toLowerCase().endsWith(".pdf")) {
          try {
            const info = await API.pdfInfo(path, "");
            if (info.needs_password) {
              entry.needsPassword = true;
              const pw = await askPassword(entry.name);
              if (pw) {
                const retry = await API.pdfInfo(path, pw);
                if (retry.needs_password) toast("Parola hatalı — dosya kilitli kalacak.", "error");
                else { entry.password = pw; entry.needsPassword = false; entry.pageCount = retry.page_count; }
              }
            } else entry.pageCount = info.page_count;
          } catch (err) {
            toast(entry.name + ": " + (err.detail ? err.detail.message : "dosya okunamadı"), "error");
          }
        } else if (canPreview(path)) {
          // Görsellerde piksel boyutunu göster — kuyrukta hangi görsel olduğu netleşir
          try {
            const info = await API.mediaInfo(path, "");
            if (info.width && info.height) entry.dims = `${info.width} × ${info.height}`;
            if (info.page_count > 1) entry.pageCount = info.page_count;
          } catch (_) { /* önizleme meta verisi zorunlu değil */ }
        }
        refreshQueue();
      }
      render();
    }

    async function start() {
      const required = (tool.options || []).filter((o) => o.required);
      for (const opt of required) {
        const visible = !opt.show_if || Object.entries(opt.show_if).every(([k, v]) => String(values[k]) === String(v));
        if (visible && !values[opt.name]) { toast(`"${opt.label}" alanı zorunludur.`, "error"); return; }
      }
      const payload = files.map((f) => ({ path: f.path, password: f.password || "" }));
      phase = "processing";
      lastError = null;
      render();
      try {
        currentJob = await API.createJob(tool.id, payload, values);
        poll();
      } catch (err) {
        phase = "error"; lastError = err.detail || { message: err.message };
        render();
      }
    }

    function poll() {
      clearTimeout(pollTimer);
      pollTimer = setTimeout(async () => {
        try {
          const res = await API.jobs([currentJob.id]);
          const job = res.jobs[0];
          if (!job) return;
          currentJob = job;
          if (job.status === "completed") {
            phase = "done";
            recordRecent(job);
            toast("İşlem tamamlandı.", "success");
            render();
          } else if (job.status === "failed" || job.status === "cancelled") {
            phase = "error"; lastError = job.error;
            render();
          } else {
            if (procView) procView.update(job);
            poll();
          }
        } catch (_) { poll(); }
      }, 400);
    }

    function recordRecent(job) {
      const outs = (job.result && job.result.outputs) || [];
      if (!outs.length) return;
      const path = outs[0];
      API.fileInfo(path).then((info) =>
        API.addRecent({ name: info.name, path, tool: tool.title, size: info.size, ts: Date.now() / 1000 })
          .then(() => API.settings().then((s) => { window.AppState.settings = s; })));
    }

    let procView = null;
    let queueNode = null;

    /* Dosya bilgisi (boyut/sayfa/önizleme) asenkron gelir; geldikçe kuyruğu tazeler.
       Toplu eklemede art arda gelen güncellemeler tek çizime indirgenir. */
    let queueRefreshTimer = null;
    function refreshQueue() {
      clearTimeout(queueRefreshTimer);
      queueRefreshTimer = setTimeout(() => {
        if (phase !== "setup") return;   // işlem başladıysa kuyruk zaten görünmüyor
        if (queueNode && queueNode.isConnected) queueNode.refresh();
        else render();
      }, 80);
    }

    function render() {
      container.innerHTML = "";
      if (phase === "processing") {
        procView = ProcessingView({
          onPause: () => API.pauseJob(currentJob.id),
          onResume: () => API.resumeJob(currentJob.id),
          onCancel: () => API.cancelJob(currentJob.id),
        });
        container.append(procView);
        return;
      }
      if (phase === "done") {
        container.append(ResultView({
          job: currentJob,
          onAgain: () => { phase = "setup"; render(); },
        }));
        // imza doğrulama gibi çıktısız araçların sonucu ayrıca gösterilir
        if (currentJob.result && currentJob.result.signatures) {
          const sigs = currentJob.result.signatures;
          const panel = el("div", { class: "panel", style: "margin-top:16px" },
            el("h2", null, "İmza Raporu"));
          if (!sigs.length) panel.append(el("div", { class: "empty-note" }, currentJob.result.message || "İmza yok."));
          sigs.forEach((s) => panel.append(el("div", { class: "dep-row" },
            el("span", { class: "dep-name" }, s.field || "İmza"),
            el("span", { class: "dep-state " + (s.intact && s.valid_crypto ? "ok" : "missing") },
              s.intact && s.valid_crypto ? "✓ Geçerli" : "✕ Sorunlu"),
            el("span", { class: "hint" }, s.signer || s.error || ""))));
          container.append(panel);
        }
        if (currentJob.result && currentJob.result.identical === false) {
          /* karşılaştırma özeti ResultView mesajında gösterildi */
        }
        return;
      }
      if (phase === "error") {
        container.append(ErrorView({
          error: lastError,
          onRetry: () => { phase = "setup"; render(); start(); },
          onReset: () => { files.length = 0; phase = "setup"; render(); },
        }));
        return;
      }

      // setup
      const main = el("div", { class: "workspace-main" });
      if (tool.notice) {
        main.append(el("div", { class: "notice-box", role: "note" },
          el("span", { class: "notice-icon", html: icon("alert") }),
          el("span", null, tool.notice)));
      }
      main.append(UploadZone({
        accept: tool.accept, multiple: tool.multiple, compact: files.length > 0,
        onFiles: addFiles,
      }));
      if (files.length) {
        // reorder/sort yalnızca kuyruğu tazeler: thumbnail'lar yeniden yüklenmez.
        queueNode = FileQueue({
          files, reorderable: tool.multiple,
          onChange: (reason) => (reason === "reorder" ? queueNode.refresh() : render()),
        });
        main.append(queueNode);
      }
      const ready = files.length >= tool.min_files;
      main.append(el("div", { class: "action-bar" },
        el("button", { class: "btn btn-primary", disabled: ready ? null : "true", onClick: start },
          tool.action_label),
        files.length ? el("button", {
          class: "btn btn-ghost", onClick: () => { files.length = 0; render(); },
        }, "Temizle") : null));

      for (const o of tool.options || []) if (o.type === "hidden") values[o.name] = o.default;
      const optPanel = el("div", { class: "panel" },
        el("h2", null, "Seçenekler"),
        el("div", { class: "options-panel" },
          OutputDirPicker({ values }),
          OptionsForm({ options: tool.options || [], values })));
      container.append(el("div", { class: "workspace" }, main, optPanel));

      // metadata aracı: dosya eklenince mevcut meta verileri forma doldur
      if (tool.custom_ui === "metadata" && files.length) {
        API.pdfMetadata(files[0].path, files[0].password).then((res) => {
          const meta = res.metadata || {};
          for (const key of ["title", "author", "subject", "keywords"]) {
            if (values[key] === undefined || values[key] === "") {
              values[key] = meta[key] || "";
              const input = container.querySelector(`input[aria-label="${
                (tool.options.find((o) => o.name === key) || {}).label}"]`);
              if (input) input.value = values[key];
            }
          }
        }).catch(() => {});
      }
    }

    render();
    // ana sayfadan bırakılan dosyalar varsa otomatik ekle
    const stashed = window.takeStash(tool.accept);
    if (stashed.length) addFiles(stashed);
    window.currentDropTarget = addFiles;
  };

  /* ================= ORGANIZE — özel ekran (§28) ================= */
  function organizeWorkspace(root, tool) {
    let file = null;      // {name, path, password, pageCount}
    let plan = [];        // [{page, rotation, blank}]
    let phase = "setup";
    let currentJob = null;
    let procView = null;
    let organizeOutputDir = "";

    root.append(
      el("button", { class: "back-link", onClick: () => history.back() },
        el("span", { html: icon("chevronLeft") }), "Geri"),
      el("div", { class: "page-header" },
        el("h1", null, tool.title), el("div", { class: "sub" }, tool.description)));
    const container = el("div");
    root.append(container);

    async function addFile(paths) {
      if (phase === "processing") {
        toast("İşlem sürerken dosya eklenemez. Önce bitmesini bekleyin.", "error");
        return;
      }
      const path = (paths || [])[0];
      if (!path || !path.toLowerCase().endsWith(".pdf")) { toast("PDF dosyası seçin.", "error"); return; }
      if (file && file.path !== path) toast("Yeni belge açıldı, sayfa düzeni sıfırlandı.", "info");
      const entry = { name: path.split(/[\\/]/).pop(), path, password: "" };
      try {
        let info = await API.pdfInfo(path, "");
        if (info.needs_password) {
          const pw = await askPassword(entry.name);
          if (!pw) return;
          info = await API.pdfInfo(path, pw);
          if (info.needs_password) { toast("Parola hatalı.", "error"); return; }
          entry.password = pw;
        }
        entry.pageCount = info.page_count;
      } catch (err) {
        toast(err.detail ? err.detail.message : "Dosya açılamadı.", "error");
        return;
      }
      file = entry;
      plan = Array.from({ length: entry.pageCount }, (_, i) => ({ page: i, rotation: 0 }));
      phase = "setup";
      render();
    }

    async function start() {
      if (!file || !plan.length) { toast("En az bir sayfa kalmalı.", "error"); return; }
      phase = "processing"; render();
      try {
        currentJob = await API.createJob(tool.id,
          [{ path: file.path, password: file.password }],
          { plan: plan.map((p) => ({ page: p.blank ? -1 : p.page, rotation: p.rotation })),
            output_dir: organizeOutputDir || undefined });
        poll();
      } catch (err) {
        phase = "setup"; render();
        toast(err.detail ? err.detail.message : err.message, "error");
      }
    }

    function poll() {
      setTimeout(async () => {
        const res = await API.jobs([currentJob.id]);
        const job = res.jobs[0];
        currentJob = job;
        if (job.status === "completed") { phase = "done"; toast("Kaydedildi.", "success"); render(); }
        else if (job.status === "failed" || job.status === "cancelled") { phase = "error"; render(); }
        else { if (procView) procView.update(job); poll(); }
      }, 400);
    }

    function thumbNode(item, index) {
      const node = el("div", { class: "page-thumb", draggable: "true", "aria-label": `Sayfa ${index + 1}` });
      if (item.blank) {
        node.append(el("div", { class: "blank-face" }, "Boş sayfa"));
      } else {
        const img = el("img", { alt: `Sayfa ${item.page + 1}`, loading: "lazy" });
        img.src = API.thumbUrl(file.path, item.page, 200, file.password);
        if (item.rotation) img.style.transform = `rotate(${item.rotation}deg)`;
        node.append(img);
        if (item.rotation) node.append(el("div", { class: "rot-note" }, item.rotation + "°"));
      }
      node.append(
        el("div", { class: "pno" }, String(index + 1)),
        el("div", { class: "thumb-actions" },
          !item.blank && el("button", {
            title: "90° döndür", "aria-label": "Döndür", html: icon("rotateCw"),
            onClick: (e) => { e.stopPropagation(); item.rotation = (item.rotation + 90) % 360; render(); },
          }),
          el("button", {
            title: "Sayfayı sil", "aria-label": "Sil", html: icon("trash"),
            onClick: (e) => { e.stopPropagation(); plan.splice(index, 1); render(); },
          })));
      node.addEventListener("dragstart", (e) => {
        e.dataTransfer.setData("text/x-page-index", String(index));
        node.classList.add("dragging");
      });
      node.addEventListener("dragend", () => node.classList.remove("dragging"));
      node.addEventListener("dragover", (e) => {
        if (e.dataTransfer.types.includes("text/x-page-index")) { e.preventDefault(); node.classList.add("dragover"); }
      });
      node.addEventListener("dragleave", () => node.classList.remove("dragover"));
      node.addEventListener("drop", (e) => {
        node.classList.remove("dragover");
        const from = parseInt(e.dataTransfer.getData("text/x-page-index"), 10);
        if (Number.isInteger(from) && from !== index) {
          e.preventDefault(); e.stopPropagation();
          const [moved] = plan.splice(from, 1);
          plan.splice(index, 0, moved);
          render();
        }
      });
      return node;
    }

    function render() {
      container.innerHTML = "";
      if (phase === "processing") {
        procView = ProcessingView({
          onPause: () => API.pauseJob(currentJob.id),
          onResume: () => API.resumeJob(currentJob.id),
          onCancel: () => API.cancelJob(currentJob.id),
        });
        container.append(procView);
        return;
      }
      if (phase === "done") {
        container.append(ResultView({ job: currentJob, onAgain: () => { phase = "setup"; render(); } }));
        return;
      }
      if (phase === "error") {
        container.append(ErrorView({
          error: currentJob && currentJob.error,
          onRetry: () => { phase = "setup"; render(); },
          onReset: () => { file = null; plan = []; phase = "setup"; render(); },
        }));
        return;
      }
      if (!file) {
        container.append(UploadZone({ accept: [".pdf"], multiple: false, onFiles: addFile }));
        return;
      }
      container.append(
        el("div", { class: "organizer-toolbar" },
          el("span", { style: "font-weight:600" }, file.name),
          el("span", { style: "color:var(--text-muted);font-size:12.5px" }, `${plan.length} sayfa`),
          el("span", { style: "flex:1" }),
          el("button", { class: "btn btn-secondary btn-sm", onClick: () => {
            plan.push({ page: -1, rotation: 0, blank: true }); render();
          }}, el("span", { html: icon("plus") }), "Boş Sayfa"),
          el("button", { class: "btn btn-secondary btn-sm", onClick: () => {
            plan = Array.from({ length: file.pageCount }, (_, i) => ({ page: i, rotation: 0 })); render();
          }}, el("span", { html: icon("refresh") }), "Sıfırla"),
          el("button", {
            class: "btn btn-secondary btn-sm",
            title: organizeOutputDir || "Varsayılan çıktı klasörü kullanılıyor",
            onClick: async () => {
              const dir = await NATIVE.pickDirectory();
              if (dir) { organizeOutputDir = dir; toast("Çıktı klasörü: " + dir, "info"); render(); }
            },
          }, el("span", { html: icon("folder") }), "Çıktı Klasörü"),
          el("button", { class: "btn btn-ghost btn-sm", onClick: () => { file = null; plan = []; render(); } }, "Dosyayı Değiştir"),
          el("button", { class: "btn btn-primary btn-sm", onClick: start }, tool.action_label)),
        el("div", { class: "page-grid" }, plan.map((item, i) => thumbNode(item, i))));
    }

    render();
    // Bırakma hedefi tüm ekran için geçerlidir (belge açıkken de yeni PDF alınır)
    window.currentDropTarget = addFile;
    const stashedPdf = window.takeStash([".pdf"]);
    if (stashedPdf.length) addFile(stashedPdf);
  }

  /* ================= AYARLAR (§39) ================= */
  Pages.settings = function (root) {
    const state = window.AppState;
    const s = { ...state.settings };

    root.append(el("div", { class: "page-header" },
      el("h1", null, "Ayarlar"),
      el("div", { class: "sub" }, "Tüm ayarlar yerel olarak saklanır.")));

    async function persist(updates) {
      state.settings = await API.saveSettings(updates);
      toast("Ayarlar kaydedildi.", "success");
    }

    // Tema
    const themeSeg = el("div", { class: "seg", role: "group", "aria-label": "Tema" },
      [["light", "Açık"], ["dark", "Koyu"], ["system", "Sistem"]].map(([v, label]) =>
        el("button", {
          class: s.theme === v ? "active" : "",
          onClick: (e) => {
            s.theme = v;
            [...themeSeg.children].forEach((b) => b.classList.remove("active"));
            e.currentTarget.classList.add("active");
            window.applyTheme(v);
            persist({ theme: v });
          },
        }, label)));

    const outDirInput = el("input", { type: "text", value: s.output_dir, "aria-label": "Çıktı klasörü" });
    const genel = el("div", { class: "panel" },
      el("h2", null, "Genel"),
      el("div", { class: "options-panel" },
        el("div", { class: "field" }, el("label", null, "Tema"), themeSeg),
        el("div", { class: "field" }, el("label", null, "Varsayılan çıktı klasörü"),
          el("div", { class: "file-pick-row" },
            outDirInput,
            el("button", { class: "btn btn-secondary btn-sm", onClick: async () => {
              const dir = await NATIVE.pickDirectory();
              if (dir) { outDirInput.value = dir; persist({ output_dir: dir }); }
            }}, "Seç")))));

    const ocrLang = el("input", { type: "text", value: s.ocr_language, "aria-label": "OCR dili" });
    ocrLang.addEventListener("change", () => persist({ ocr_language: ocrLang.value }));
    const workerInput = el("input", { type: "number", min: "1", max: "16", value: s.worker_count, "aria-label": "Worker sayısı" });
    workerInput.addEventListener("change", () => persist({ worker_count: parseInt(workerInput.value || "2", 10) }));
    const sistem = el("div", { class: "panel" },
      el("h2", null, "OCR & Sistem"),
      el("div", { class: "options-panel" },
        el("div", { class: "field" }, el("label", null, "OCR dili (tesseract kodu, örn: tur+eng)"), ocrLang),
        el("div", { class: "field" }, el("label", null, "Worker sayısı (yeniden başlatma gerektirir)"), workerInput)));

    // Kısayollar — masaüstü / Başlat menüsü
    const shortcutPanel = el("div", { class: "panel" },
      el("h2", null, "Kısayollar"),
      el("p", { style: "font-size:12.5px;color:var(--text-secondary);margin-bottom:14px" },
        "Uygulamayı masaüstünden veya Başlat menüsünden tek tıkla açın."));
    API.shortcuts().then((st) => {
      if (!st.supported) {
        shortcutPanel.append(el("div", { class: "empty-note" },
          st.reason || "Bu sistemde kısayol oluşturulamıyor."));
        return;
      }
      const rows = el("div", { style: "display:flex;flex-direction:column;gap:10px" });
      shortcutPanel.append(rows);
      for (const [key, label] of [["desktop", "Masaüstü kısayolu"],
                                  ["start_menu", "Başlat menüsü kısayolu"]]) {
        const input = el("input", { type: "checkbox" });
        input.checked = !!st[key];
        input.addEventListener("change", async () => {
          const wanted = input.checked;
          input.disabled = true;
          const res = await applyShortcuts({ [key]: wanted });
          input.disabled = false;
          input.checked = res ? !!res[key] : !wanted;   // hata olursa eski haline dön
        });
        rows.append(el("label", { class: "check-row" }, input, el("span", null, label)));
      }
      shortcutPanel.append(el("div", {
        style: "font-size:11.5px;color:var(--text-muted);margin-top:12px;word-break:break-all",
        title: st.target,
      }, "Hedef: " + st.target));
    }).catch(() => {
      shortcutPanel.append(el("div", { class: "empty-note" }, "Kısayol durumu okunamadı."));
    });

    // Hızlı Araçlar — ana sayfa ızgarasını kullanıcı belirler
    const selectedQuick = new Set(
      (s.quick_tools && s.quick_tools.length ? s.quick_tools : state.tools.filter((t) => t.quick).map((t) => t.id)));
    const quickCount = el("span", { style: "color:var(--text-muted);font-size:12.5px;font-weight:400" },
      ` ${selectedQuick.size} seçili`);

    function persistQuick() {
      // registry sırasını koru: seçim sırası değil, katalog sırası esas alınır
      const ordered = state.tools.filter((t) => selectedQuick.has(t.id)).map((t) => t.id);
      quickCount.textContent = ` ${ordered.length} seçili`;
      persist({ quick_tools: ordered });
    }

    const quickGrid = el("div", { class: "quick-pick-grid" },
      state.tools.map((t) => {
        const input = el("input", { type: "checkbox" });
        input.checked = selectedQuick.has(t.id);
        input.addEventListener("change", () => {
          if (input.checked) {
            selectedQuick.add(t.id);
          } else {
            if (selectedQuick.size <= 1) {
              input.checked = true;
              toast("En az bir hızlı araç seçili kalmalı.", "error");
              return;
            }
            selectedQuick.delete(t.id);
          }
          persistQuick();
        });
        return el("label", { class: "check-row" }, input,
          el("span", { class: "tool-icon " + t.color, style: "width:26px;height:26px;border-radius:7px", html: icon(t.icon) }),
          el("span", null, t.title));
      }));

    const quickPanel = el("div", { class: "panel" },
      el("h2", null, "Hızlı Araçlar", quickCount),
      el("p", { style: "font-size:12.5px;color:var(--text-secondary);margin-bottom:14px" },
        "Ana sayfadaki Hızlı Araçlar bölümünde görünecek araçları seçin."),
      quickGrid);

    // Bağımlılıklar
    const depPanel = el("div", { class: "panel" }, el("h2", null, "Harici Motorlar"));
    API.deps().then((report) => {
      const rows = [
        ["tesseract", "Tesseract OCR"],
        ["ghostscript", "Ghostscript"],
        ["libreoffice", "LibreOffice"],
        ["ms_office", "MS Office"],
      ];
      for (const [key, label] of rows) {
        const d = report[key] || {};
        depPanel.append(el("div", { class: "dep-row" },
          el("span", { class: "dep-name" }, label),
          el("span", { class: "dep-state " + (d.available ? "ok" : "missing") },
            d.available ? "✓ Kurulu" : "○ Bulunamadı"),
          el("span", { class: "hint" }, d.available ? d.path : d.hint || "")));
      }
      depPanel.append(el("p", { style: "font-size:12px;color:var(--text-muted);margin-top:12px" },
        "Bu motorlar isteğe bağlıdır: OCR için Tesseract, PDF/A için Ghostscript, Office dönüşümü için LibreOffice veya MS Office gerekir. Diğer tüm araçlar gömülü motorlarla çalışır."));
    });

    root.append(el("div", { class: "settings-grid" },
      genel, shortcutPanel, quickPanel, sistem, depPanel));
  };

  /* ================= HAKKINDA ================= */
  Pages.about = function (root) {
    root.append(
      el("div", { class: "page-header" }, el("h1", null, "Hakkında")),
      el("div", { class: "panel", style: "max-width:640px" },
        el("div", { style: "display:flex;align-items:center;gap:14px;margin-bottom:16px" },
          el("img", { src: "/assets/logo.svg", alt: "", style: "width:44px;height:44px" }),
          el("div", null,
            el("div", { style: "font-weight:700;font-size:17px" }, "PDF Master Pro"),
            el("div", { style: "color:var(--text-secondary);font-size:13px" }, "Sürüm 1.1.2 — %100 yerel PDF araç seti"))),
        el("p", { style: "line-height:1.6;color:var(--text-secondary)" },
          "Tüm işlemler bilgisayarınızda gerçekleşir; hiçbir dosya veya telemetri verisi dışarı gönderilmez. " +
          "Dosya boyutu sınırı ve işlem kotası yoktur."),
        el("p", { style: "margin-top:12px;font-weight:600" },
          "Yahya Haliloğlu tarafından yapılmıştır."),
        el("div", { style: "margin-top:16px;padding-top:16px;border-top:1px solid var(--border)" },
          el("div", { style: "font-weight:600;font-size:13px;margin-bottom:6px" }, "Lisans"),
          el("p", { style: "line-height:1.6;color:var(--text-secondary);font-size:12.5px" },
            "Copyright © 2026 Yahya Haliloğlu — GNU Affero Genel Kamu Lisansı v3 (AGPL-3.0). ",
            "Bu program özgür yazılımdır; lisans koşulları altında dağıtabilir ve ",
            "değiştirebilirsiniz. HİÇBİR GARANTİ VERİLMEZ."),
          el("p", { style: "line-height:1.6;color:var(--text-muted);font-size:12px;margin-top:8px" },
            "Lisans metni kurulum klasöründeki LICENSE.txt dosyasındadır. ",
            "Kullanılan kütüphanelerin lisansları: THIRD-PARTY-LICENSES.md"),
          el("p", { style: "line-height:1.6;color:var(--text-muted);font-size:12px;margin-top:8px" },
            "Kaynak kod: github.com/YahyaLom/everyPdf")),
        el("div", { style: "margin-top:16px;display:flex;gap:8px;flex-wrap:wrap" },
          ["LOCAL", "PRIVATE", "FAST", "UNLIMITED", "PROFESSIONAL"].map((t) =>
            el("span", { style: "font-size:11px;font-weight:600;letter-spacing:.5px;padding:4px 10px;border-radius:999px;background:var(--bg-subtle);color:var(--text-secondary)" }, t)))));
  };
})();
