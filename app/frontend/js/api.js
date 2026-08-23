/* Yerel API istemcisi + native köprü (pywebview). Tüm istekler 127.0.0.1'e gider. */
(function () {
  async function request(method, url, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    if (!res.ok) {
      let detail = { code: "http_" + res.status, message: "İstek başarısız oldu." };
      try {
        const data = await res.json();
        if (data.detail) detail = data.detail;
      } catch (_) { /* gövde json değil */ }
      const err = new Error(detail.message || "Hata");
      err.detail = detail;
      throw err;
    }
    const ct = res.headers.get("content-type") || "";
    return ct.includes("json") ? res.json() : res;
  }

  window.API = {
    tools: () => request("GET", "/api/tools"),
    settings: () => request("GET", "/api/settings"),
    saveSettings: (updates) => request("POST", "/api/settings", { updates }),
    deps: () => request("GET", "/api/deps"),
    createJob: (tool_id, files, params) =>
      request("POST", "/api/jobs", { tool_id, files, params }),
    jobs: (ids) => request("GET", "/api/jobs?ids=" + (ids || []).join(",")),
    cancelJob: (id) => request("POST", `/api/jobs/${id}/cancel`),
    pauseJob: (id) => request("POST", `/api/jobs/${id}/pause`),
    resumeJob: (id) => request("POST", `/api/jobs/${id}/resume`),
    pdfInfo: (path, password) =>
      request("GET", `/api/pdf/info?path=${encodeURIComponent(path)}&password=${encodeURIComponent(password || "")}`),
    pdfMetadata: (path, password) =>
      request("POST", "/api/pdf/metadata", { path, password: password || "" }),
    fileInfo: (path) => request("GET", `/api/fileinfo?path=${encodeURIComponent(path)}`),
    saveCopy: (src, dest) => request("POST", "/api/savecopy", { src, dest }),
    addRecent: (entry) => request("POST", "/api/recent", entry),
    shortcuts: () => request("GET", "/api/shortcuts"),
    /* Yalnızca gönderilen konumlar değişir: {desktop: true} sadece masaüstünü etkiler */
    saveShortcuts: (desired) => request("POST", "/api/shortcuts", desired),
    /* PDF sayfası veya görsel — tek uç, dosya türüne göre sunucu yönlendirir */
    thumbUrl: (path, page, width, password) =>
      `/api/thumb?path=${encodeURIComponent(path)}&page=${page || 0}&width=${width || 160}` +
      (password ? `&password=${encodeURIComponent(password)}` : ""),
  };

  /* Sürükle-bırak: WebView2 dosyanın disk yolunu vermez, içeriğini verir.
     İçerik yerel sunucuya aktarılır, sunucu geçici klasöre yazıp gerçek yolu
     döndürür — böylece sürükle-bırak her dosya türünde "Dosya Seç" ile aynı
     şekilde çalışır. İlerleme gösterilebilsin diye fetch yerine XHR. */
  window.API.uploadDropped = function (file, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/upload?name=" + encodeURIComponent(file.name));
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      if (onProgress) {
        xhr.upload.addEventListener("progress", (e) => {
          if (e.lengthComputable) onProgress(e.loaded / e.total);
        });
      }
      const fail = (fallback) => {
        let detail = null;
        try { detail = (JSON.parse(xhr.responseText) || {}).detail; } catch (_) { /* json değil */ }
        const err = new Error((detail && detail.message) || fallback);
        err.detail = detail || { code: "upload_failed", message: fallback };
        reject(err);
      };
      xhr.addEventListener("load", () => {
        if (xhr.status < 200 || xhr.status >= 300) return fail("Dosya aktarılamadı.");
        let data = null;
        try { data = JSON.parse(xhr.responseText); } catch (_) { /* json değil */ }
        if (data && data.path) resolve(data);
        else fail("Dosya aktarılamadı.");
      });
      xhr.addEventListener("error", () => fail("Dosya aktarılamadı."));
      xhr.addEventListener("abort", () => fail("Aktarım iptal edildi."));
      xhr.send(file);
    });
  };

  /* Aynı uç PDF'lerde sayfa sayısını, görsellerde kare sayısı + piksel boyutunu
     döndürür; okunabilirlik için ikinci bir ad verilir. */
  window.API.mediaInfo = window.API.pdfInfo;

  /* ---- Native köprü: pywebview varsa gerçek diyaloglar, yoksa tarayıcı fallback ---- */
  function bridge() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  window.NATIVE = {
    available: () => !!bridge(),

    async openFiles(accept, multiple) {
      const b = bridge();
      if (b) return (await b.open_files(accept || null, multiple !== false)) || [];
      // Tarayıcı geliştirme modu: gerçek dosya yolu alınamaz — yol elle girilir
      const raw = prompt(
        "Masaüstü penceresi dışında (geliştirme modu) dosya yolu elle girilir.\n" +
        "Dosya yollarını noktalı virgülle ayırarak yazın:"
      );
      return raw ? raw.split(";").map((s) => s.trim()).filter(Boolean) : [];
    },

    async pickDirectory() {
      const b = bridge();
      if (b) return (await b.pick_directory()) || "";
      return prompt("Klasör yolu girin:") || "";
    },

    async saveFile(defaultName) {
      const b = bridge();
      if (b) return (await b.save_file(defaultName || "cikti.pdf")) || "";
      return prompt("Kaydedilecek tam yolu girin:", defaultName) || "";
    },

    async openPath(path) {
      const b = bridge();
      if (b) return b.open_path(path);
      window.open("file:///" + path.replace(/\\/g, "/"));
      return true;
    },

    async showInFolder(path) {
      const b = bridge();
      if (b) return b.show_in_folder(path);
      return false;
    },
  };
})();
