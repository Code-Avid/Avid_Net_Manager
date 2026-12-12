(function () {
  "use strict";
  const CFG = window.APP_CONFIG, I18N = window.I18N;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  let S = {};            // settings
  let api = null;
  let system = "";
  let busy = false;
  let lastBeginner = null;
  const st = { hours: CFG.beginner.defaultHours, days: CFG.pro.defaultDays, view: "analyze" };

  // ---------- i18n / formatting ----------
  function t(key, vars) {
    let s = (I18N[S.lang] || {})[key];
    if (s == null) s = I18N.fa[key] != null ? I18N.fa[key] : key;
    if (vars) for (const k in vars) s = s.split("{" + k + "}").join(vars[k]);
    return s;
  }
  const nf = (n, d = 0) =>
    new Intl.NumberFormat(S.lang === "fa" ? "fa-IR" : "en-US", { maximumFractionDigits: d }).format(n);
  function fmtBytes(b) {
    const u = ["B", "KB", "MB", "GB", "TB"];
    let i = 0, v = b;
    while (v >= 1024 && i < 4) { v /= 1024; i++; }
    return nf(v, i ? 2 : 0) + " " + t("unit." + u[i]);
  }
  function periodLabel(p) {
    if (I18N[S.lang]["period." + p.id]) return t("period." + p.id);
    return p.hours % 24 === 0 ? t("period.genericDays", { n: nf(p.hours / 24) })
                              : t("period.genericHours", { n: nf(p.hours) });
  }
  const setS = (k, v) => { S[k] = v; return api.set_setting(k, v); };

  // ---------- rendering ----------
  function applyI18n() {
    $$("[data-i18n]").forEach(e => { e.textContent = t(e.dataset.i18n); });
    document.documentElement.lang = S.lang;
    document.documentElement.dir = (S.lang === "fa" || CFG.rtlInEnglish) ? "rtl" : "ltr";
    $("#footer").textContent = t("footer", { os: system });
    $("#levelBadge").textContent = t("level." + S.level);
    document.title = t("app.title");
    buildSegs();
    buildAbout();
  }
  function applyTheme() {
    document.body.classList.toggle("dark", S.theme === "dark");
    if (api && api.set_titlebar) api.set_titlebar(S.theme === "dark");
  }
  function seg(el, items, current, onPick) {
    el.textContent = "";
    items.forEach(it => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = it.label;
      if (String(it.value) === String(current)) b.className = "on";
      b.onclick = () => onPick(it.value);
      el.appendChild(b);
    });
  }
  function buildSegs() {
    seg($("#periodSeg"), CFG.beginner.periods.map(p => ({ value: p.hours, label: periodLabel(p) })), st.hours,
      v => { st.hours = v; setS("beginner_hours", v); buildSegs(); });
    const presets = CFG.pro.presets.map(d => ({ value: d, label: nf(d) + " " + t("pro.days") }));
    presets.push({ value: 0, label: t("pro.all") });
    seg($("#proSeg"), presets, st.days, v => {
      st.days = v; setS("pro_days", v);
      $("#daysInput").value = v || ""; buildSegs();
    });
    const langs = [{ value: "fa", label: t("lang.fa") }, { value: "en", label: t("lang.en") }];
    seg($("#reportLangSeg"), langs, S.report_lang, v => { setS("report_lang", v); buildSegs(); });
    seg($("#langSeg"), langs, S.lang, async v => { await setS("lang", v); applyI18n(); renderLevel(); redrawResults(); });
  }
  const ICONS = {
    github: '<svg class="i" viewBox="0 0 24 24"><path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"/></svg>',
    instagram: '<svg class="i" viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="20" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><path d="M17.5 6.5h.01"/></svg>',
  };
  function buildAbout() {
    const box = $("#aboutLinks");
    box.textContent = "";
    let n = 0;
    Object.keys(CFG.links || {}).forEach(k => {
      const url = CFG.links[k];
      if (!url) return;
      n++;
      const b = document.createElement("button");
      b.type = "button"; b.className = "link"; b.title = url;
      b.innerHTML = ICONS[k] || "";            // static, trusted icon markup
      const s = document.createElement("span");
      s.className = "t"; s.textContent = t("link." + k);
      b.appendChild(s);
      b.onclick = () => api.open_url(url);
      box.appendChild(b);
    });
    $("#about").classList.toggle("hidden", !n);
  }
  function showView(v) {
    st.view = v;
    ["analyze", "level", "settings"].forEach(n => $("#view-" + n).classList.toggle("hidden", n !== v));
    $$(".tab").forEach(b => b.classList.toggle("active", b.dataset.view === v));
  }
  function renderLevel() {
    $("#panelBeginner").classList.toggle("hidden", S.level !== "beginner");
    $("#panelPro").classList.toggle("hidden", S.level !== "pro");
    $$(".opt").forEach(b => b.classList.toggle("on", b.dataset.level === S.level));
    $("#levelBadge").textContent = t("level." + S.level);
    hideResults();
  }
  function hideResults() {
    ["resultBeginner", "resultPro", "errorBox"].forEach(id => $("#" + id).classList.add("hidden"));
  }
  function setBusy(on, code) {
    busy = on;
    $("#busyBox").classList.toggle("hidden", !on);
    ["btnCheck", "btnPro"].forEach(id => { $("#" + id).disabled = on; });
    if (on) $("#statusText").textContent = t("status." + (code || "extracting"));
  }
  function showError(text) {
    setBusy(false);
    $("#errorText").textContent = text;
    $("#errorBox").classList.remove("hidden");
  }

  // ---------- beginner table ----------
  const COPY_ICON = '<svg class="i" viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
  const CHECK_ICON = '<svg class="i" viewBox="0 0 24 24"><path d="M20 6 9 17l-5-5"/></svg>';
  async function copyText(text, btn) {
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { /* fall back below */ }
    if (!ok) {
      const ta = document.createElement("textarea");
      ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      ta.remove();
    }
    if (!ok) return;
    btn.classList.add("ok"); btn.innerHTML = CHECK_ICON; btn.title = t("table.copied");
    setTimeout(() => { btn.classList.remove("ok"); btn.innerHTML = COPY_ICON; btn.title = t("table.copy"); }, 1200);
  }
  function renderTable(res) {
    lastBeginner = res;
    const tb = $("#tbody");
    tb.textContent = "";
    $("#saveNote").textContent = "";
    res.rows.forEach((r, i) => {
      const tr = document.createElement("tr");
      const cell = (txt, cls) => { const td = document.createElement("td"); td.textContent = txt; td.className = cls || ""; tr.appendChild(td); return td; };
      cell(nf(i + 1), "num");
      const nm = cell(r.name, "name");
      if (r.identity) nm.title = r.identity;
      const vol = cell(fmtBytes(r.total_bytes), "vol");
      vol.title = t("result.download") + ": " + fmtBytes(r.download_bytes || 0) + "  |  " + t("result.upload") + ": " + fmtBytes(r.upload_bytes || 0);
      const p = document.createElement("td");
      p.className = "path";
      const box = document.createElement("div");
      box.className = "pathbox";
      const txt = document.createElement("span");
      txt.textContent = r.install_folder || t("table.unknown");
      box.appendChild(txt);
      if (r.install_folder) {
        if (r.executable_path) p.title = r.executable_path;
        const b = document.createElement("button");
        b.type = "button"; b.className = "copy"; b.title = t("table.copy"); b.innerHTML = COPY_ICON;
        b.onclick = () => copyText(r.install_folder, b);
        box.appendChild(b);
      }
      p.appendChild(box);
      tr.appendChild(p);
      tb.appendChild(tr);
    });
    $("#tableSummary").textContent = res.rows.length
      ? t("table.summary", { n: nf(res.rows.length), total: nf(res.apps_found), bytes: fmtBytes(res.total_bytes) })
      : t("table.empty");
    $("#btnSaveTable").classList.toggle("hidden", !res.rows.length);
    $("#resultBeginner").classList.remove("hidden");
  }

  // ---------- pro result ----------
  function renderPro(res) {
    const stats = $("#proStats");
    stats.textContent = "";
    const add = (label, value) => {
      const d = document.createElement("div"); d.className = "stat";
      const b = document.createElement("b"); b.textContent = value;
      const s = document.createElement("span"); s.textContent = label;
      d.append(b, s); stats.appendChild(d);
    };
    add(t("result.download"), fmtBytes(res.download_bytes));
    add(t("result.upload"), fmtBytes(res.upload_bytes));
    add(t("result.total"), fmtBytes(res.total_bytes));
    add(t("result.apps"), nf(res.apps_found));
    if (res.available_from) add(t("result.range"), res.available_from.slice(0, 10) + " → " + (res.available_to || "").slice(0, 10));
    $("#proFolder").textContent = res.folder;
    $("#proFiles").textContent = t("result.files") + ": " + res.files.join(" · ");
    $("#proWarn").classList.toggle("hidden", !res.range_limited);
    $("#btnOpenReport").onclick = () => api.open_folder(res.folder);
    $("#resultPro").classList.remove("hidden");
  }
  const redrawResults = () => {
    if (lastBeginner && !$("#resultBeginner").classList.contains("hidden")) renderTable(lastBeginner);
  };

  // ---------- running ----------
  async function begin(req) {
    if (busy) return;
    hideResults();
    setBusy(true, "extracting");
    const r = await api.start_analysis(req);
    if (!r.ok) {
      showError(r.error === "admin_denied" ? t("err.admin") : r.error === "busy" ? t("err.busy") : t("err.invalid"));
    } else if (r.relaunched) {
      $("#statusText").textContent = t("status.relaunch");
    }
  }
  function runBeginner() {
    const count = Math.min(CFG.beginner.maxCount, Math.max(1, parseInt($("#countInput").value, 10) || CFG.beginner.defaultCount));
    $("#countInput").value = count;
    begin({ level: "beginner", hours: st.hours, count });
  }
  function runPro() {
    const custom = parseInt($("#daysInput").value, 10);
    const days = Number.isFinite(custom) && custom > 0 ? Math.min(CFG.pro.maxDays, custom)
      : (st.days >= 0 ? st.days : CFG.pro.defaultDays);
    begin({ level: "pro", days, report_lang: S.report_lang });
  }

  window.onProgress = code => { $("#statusText").textContent = t("status." + code); };
  window.onDone = res => {
    setBusy(false);
    if (res.level === "beginner") renderTable(res); else renderPro(res);
  };
  window.onFail = msg => showError(msg === "__admin_denied__" ? t("err.admin") : msg);

  // ---------- init ----------
  function bind() {
    $$(".tab").forEach(b => b.onclick = () => showView(b.dataset.view));
    $$(".opt").forEach(b => b.onclick = async () => { await setS("level", b.dataset.level); renderLevel(); showView("analyze"); });
    $("#swTheme").onclick = async () => { await setS("theme", S.theme === "dark" ? "light" : "dark"); applyTheme(); };
    $("#btnCopyError").onclick = async e => {
      const b = e.currentTarget, text = $("#errorText").textContent;
      try { await navigator.clipboard.writeText(text); } catch (x) {
        const ta = document.createElement("textarea"); ta.value = text; ta.style.cssText = "position:fixed;opacity:0";
        document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); } catch (y) {} ta.remove();
      }
      b.textContent = t("table.copied");
      setTimeout(() => { b.textContent = t("err.copy"); }, 1200);
    };
    $("#btnCheck").onclick = runBeginner;
    $("#btnPro").onclick = runPro;
    $("#daysInput").oninput = () => { const v = parseInt($("#daysInput").value, 10); if (v > 0) { st.days = -1; buildSegs(); } };
    $$(".btnBrowse").forEach(b => b.onclick = async () => {
      const p = await api.choose_folder();
      if (p) { S.output_dir = p; $$(".folderInput").forEach(i => i.value = p); }
    });
    $$(".btnOpenFolder").forEach(b => b.onclick = () => api.open_folder(S.output_dir));
    $("#btnSaveTable").onclick = async () => {
      const r = await api.save_last_table();
      $("#saveNote").textContent = r.ok ? t("table.saved", { path: r.path }) : (r.error || "");
    };
  }

  let booted = false;
  async function boot() {
    if (booted) return;
    booted = true;
    api = window.pywebview.api;
    const boot = await api.get_bootstrap();
    S = boot.settings;
    system = boot.system;
    st.hours = S.beginner_hours || CFG.beginner.defaultHours;
    st.days = S.pro_days != null ? S.pro_days : CFG.pro.defaultDays;
    $("#countInput").value = S.beginner_count || CFG.beginner.defaultCount;
    $("#daysInput").value = st.days || "";
    $$(".folderInput").forEach(i => i.value = S.output_dir);
    bind();
    applyTheme();
    applyI18n();
    renderLevel();
    showView("analyze");
    if (boot.pending) {                      // came back from the UAC relaunch
      const p = boot.pending;
      if (p.level === "beginner") { st.hours = p.hours; $("#countInput").value = p.count; }
      else { st.days = p.days; $("#daysInput").value = p.days || ""; }
      buildSegs();
      begin(p);
    }
  }

  // ---------- browser preview (no Python): lets you design the UI by opening index.html ----------
  function installMock() {
    const rows = [["chrome", "C:\\Program Files\\Google\\Chrome\\Application", 8.2e9], ["Telegram", "C:\\Users\\You\\AppData\\Roaming\\Telegram Desktop", 3.1e9],
      ["svchost", "C:\\Windows\\System32", 9.4e8], ["steam", "C:\\Program Files (x86)\\Steam", 5.5e8], ["Code", "", 1.2e8]];
    window.pywebview = { api: {
      get_bootstrap: async () => ({ settings: { theme: "light", lang: "fa", level: "beginner", output_dir: "C:\\Users\\You\\Desktop",
        beginner_hours: 24, beginner_count: 10, pro_days: 30, report_lang: "fa" }, pending: null, system: "Windows 11 (preview)" }),
      set_setting: async () => true, open_url: async u => { window.open(u); return true; }, choose_folder: async () => null, open_folder: async () => true,
      save_last_table: async () => ({ ok: true, path: "C:\\Users\\You\\Desktop\\NetUsage_Top.csv" }),
      start_analysis: async req => {
        setTimeout(() => window.onProgress("processing"), 600);
        setTimeout(() => window.onDone(req.level === "pro"
          ? { level: "pro", folder: "C:\\Users\\You\\Desktop\\NetUsage_Report_X", files: ["AI_INTERNET_USAGE_REPORT.txt", "internet_usage.json", "internet_usage.csv", "internet_usage_daily.csv"],
              apps_found: 42, download_bytes: 1.1e10, upload_bytes: 2.2e9, total_bytes: 1.32e10, available_from: "2026-11-10 00:00:00", available_to: "2026-12-12 12:00:00", range_limited: true }
          : { level: "beginner", rows: rows.map(r => ({ name: r[0], install_folder: r[1], executable_path: "", total_bytes: r[2] })), apps_found: 42, total_bytes: 1.3e10 }), 1400);
        return { ok: true };
      } } };
    boot();
  }
  window.addEventListener("pywebviewready", boot);
  if (window.pywebview && window.pywebview.api) boot();
  window.addEventListener("load", () => setTimeout(() => { if (!window.pywebview) installMock(); }, 900));
})();
