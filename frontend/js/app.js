// DriverForge — aplicação (vistas, render, interações).
const S = { scan: null, updates: null, sys: null, isAdmin: false, scanning: false };
const $ = (id) => document.getElementById(id);
const CIRC = 628;

// ---------------------------------------------------------------- utils
function classCode(cls) {
  if (!cls) return "DRV";
  const map = {
    Display: "GPU", Net: "NET", Media: "AUD", AudioEndpoint: "AUD",
    USB: "USB", HIDClass: "HID", Keyboard: "KBD", Mouse: "MSE",
    DiskDrive: "DSK", System: "SYS", Processor: "CPU", Bluetooth: "BT",
    Printer: "PRN", Monitor: "MON", SoftwareComponent: "SW", Firmware: "FW",
    SCSIAdapter: "STG", USBDevice: "USB", Image: "CAM", Camera: "CAM",
  };
  return map[cls] || cls.substring(0, 3).toUpperCase();
}
function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}
function toast(title, desc, kind) {
  const el = document.createElement("div");
  el.className = "toast " + (kind || "");
  el.innerHTML = `<div class="tt">${esc(title)}</div>${desc ? `<div class="td">${esc(desc)}</div>` : ""}`;
  $("toasts").appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transform = "translateX(20px)"; }, 4200);
  setTimeout(() => el.remove(), 4600);
}
function confirmModal(title, body, okLabel) {
  return new Promise((resolve) => {
    $("modalTitle").textContent = title;
    $("modalBody").textContent = body;
    $("modalOk").textContent = okLabel || "Confirmar";
    $("modalBg").classList.add("show");
    const close = (v) => { $("modalBg").classList.remove("show"); $("modalOk").onclick = null; $("modalCancel").onclick = null; resolve(v); };
    $("modalOk").onclick = () => close(true);
    $("modalCancel").onclick = () => close(false);
  });
}

// ---------------------------------------------------------------- gauge
function setGauge(score, animate) {
  const fill = $("gaugeFill");
  const off = CIRC * (1 - Math.max(0, Math.min(100, score)) / 100);
  fill.style.strokeDashoffset = off;
  let color = "url(#sigGrad)", label = "Excelente";
  if (score < 30) { color = "var(--bad)"; label = "Crítico"; }
  else if (score < 50) { color = "var(--bad)"; label = "Precisa de atenção"; }
  else if (score < 70) { color = "var(--warn)"; label = "Aceitável"; }
  else if (score < 85) { color = "var(--ok)"; label = "Bom"; }
  else { color = "var(--ok)"; label = "Excelente"; }
  fill.style.stroke = color;
  $("scoreU").textContent = "";
  if (animate) {
    let cur = 0; const target = Math.round(score);
    const step = () => { cur += Math.max(1, Math.ceil((target - cur) / 6)); if (cur >= target) cur = target; $("scoreVal").textContent = cur; if (cur < target) requestAnimationFrame(step); };
    step();
  } else { $("scoreVal").textContent = Math.round(score); }
  $("scoreLabel").textContent = label;
}

// ---------------------------------------------------------------- views
function switchView(name) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  $("view-" + name).classList.add("active");
  document.querySelectorAll(".nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  if (name === "updates" && !S.sdioLoaded) { S.sdioLoaded = true; loadSdio(); }
}

// ---------------------------------------------------------- fonte open source (SDIO)
async function loadSdio() {
  try {
    const r = await API.get("/api/source/opensource");
    if (!r || !r.ok) return;
    $("sdioVer").textContent = r.version ? ("v" + r.version) : "disponível";
    const get = $("btnSdioGet"), open = $("btnSdioOpen");
    if (r.installed) {
      get.textContent = "Reinstalar";
      open.style.display = "";
    } else {
      open.style.display = "none";
    }
  } catch (e) {
    $("sdioVer").textContent = "indisponível";
  }
}
async function getSdio() {
  const ok = await confirmModal(
    "Transferir banco open source (SDIO)",
    "Vai transferir o Snappy Driver Installer Origin do site oficial do autor. É open source (GPL); os driverpacks são da comunidade e não têm verificação WHQL da Microsoft. Nada é instalado automaticamente — abre a ferramenta para você decidir.",
    "Transferir");
  if (!ok) return;
  $("btnSdioGet").disabled = true;
  $("sdioMsg").textContent = "A transferir o SDIO…";
  try {
    const res = await API.runJob("opensource-download", null, (j) => { $("sdioMsg").textContent = j.message; });
    if (res && res.ok) {
      $("sdioMsg").textContent = "SDIO pronto (v" + (res.version || "?") + "). Clique em “Abrir banco”.";
      $("btnSdioOpen").style.display = "";
      $("btnSdioGet").textContent = "Reinstalar";
      toast("Banco open source pronto", "SDIO transferido com sucesso.", "ok");
    } else {
      $("sdioMsg").textContent = (res && res.error) || "Falha na transferência.";
      toast("Não foi possível transferir", (res && res.error) || "", "bad");
    }
  } catch (e) {
    $("sdioMsg").textContent = e.message || "Erro.";
    toast("Erro", e.message || "", "bad");
  } finally {
    $("btnSdioGet").disabled = false;
  }
}
async function openSdio() {
  const r = await API.post("/api/source/opensource/launch", {});
  if (r && r.ok) toast("A abrir o banco de drivers", "O SDIO vai abrir numa janela própria.", "ok");
  else toast("Não foi possível abrir", (r && r.error) || "", "bad");
}

// ---------------------------------------------------------------- sysinfo
async function loadSystem() {
  const r = await API.get("/api/sysinfo");
  if (!r.ok) return;
  S.sys = r;
  $("tbMachine").textContent = `${r.manufacturer || ""} ${r.model || r.computerName || ""}`.trim() || r.computerName;
  $("tbOs").textContent = `${r.os} · build ${r.build} · ${r.arch}`;
  $("tbCpu").textContent = (r.cpu || "—").replace(/\s+/g, " ").replace(/ (CPU|Processor).*/i, "").trim().split(" ").slice(0, 4).join(" ");
  $("tbGpu").textContent = (r.gpu || "—").replace("NVIDIA ", "").replace("AMD ", "").trim();
  $("tbRam").textContent = r.ramGB ? r.ramGB + " GB" : "—";
  const specs = [
    ["Nome do computador", r.computerName], ["Sistema operativo", r.os],
    ["Versão / build", `${r.osVersion} (${r.build})`], ["Arquitetura", r.arch],
    ["Fabricante", r.manufacturer], ["Modelo", r.model],
    ["Processador", r.cpu], ["Núcleos / lógicos", `${r.cores} / ${r.logical}`],
    ["Memória RAM", r.ramGB + " GB"], ["Placa gráfica", r.gpu],
    ["Driver da GPU", r.gpuDriver], ["BIOS", r.bios],
  ];
  $("specs").innerHTML = specs.map(([k, v]) => `<div class="spec"><div class="k">${esc(k)}</div><div class="v">${esc(v || "—")}</div></div>`).join("");
}

async function loadAdmin() {
  const r = await API.get("/api/admin");
  S.isAdmin = !!(r && r.isAdmin);
  const chip = $("adminChip");
  chip.classList.toggle("ok", S.isAdmin);
  $("adminText").textContent = S.isAdmin ? "Administrador" : "Sem privilégios";
}

// ---------------------------------------------------------------- scan
async function doScan() {
  if (S.scanning) return;
  S.scanning = true;
  $("btnScan").disabled = true;
  $("gauge").classList.add("scanning");
  $("scanbar").classList.remove("hidden");
  $("scoreVal").textContent = "";
  $("scoreLabel").textContent = "A analisar…";
  try {
    const res = await API.runJob("scan", null, (j) => { $("scanMsg").textContent = j.message; });
    S.scan = res;
    $("gauge").classList.remove("scanning");
    renderDashboard();
    renderDrivers();
    // Encadeia a procura real na Microsoft.
    $("scanMsg").textContent = "A procurar drivers verificados na Microsoft…";
    try {
      const up = await API.runJob("search");
      if (up.ok) { S.updates = up.updates || []; renderUpdates(); updateBadges(); recomputeWithUpdates(); }
      else toast("Procura de atualizações indisponível", up.error || "Windows Update não respondeu", "warn");
    } catch (e) { toast("Procura de atualizações falhou", e.message, "warn"); }
    toast("Análise concluída", `${S.scan.summary.totalDrivers} drivers · ${S.scan.summary.problemDevices} problema(s)`, "ok");
  } catch (e) {
    $("gauge").classList.remove("scanning");
    toast("Falha na análise", e.message, "bad");
    $("scoreLabel").textContent = "Erro na análise";
  } finally {
    S.scanning = false;
    $("btnScan").disabled = false;
    $("scanbar").classList.add("hidden");
    $("btnGotoUpdates").disabled = false;
  }
}

function recomputeWithUpdates() {
  // Integra as atualizações reais na pontuação (cada uma -4, limite -40).
  if (!S.scan) return;
  const n = (S.updates || []).length;
  let score = S.scan.summary.healthScore - Math.min(n * 4, 40);
  score = Math.max(0, Math.min(100, score));
  S.scan.summary.effectiveScore = score;
  setGauge(score, true);
}

function renderDashboard() {
  const sm = S.scan.summary;
  setGauge(sm.healthScore, true);
  $("stTotal").textContent = sm.totalDrivers;
  $("stProblems").textContent = sm.problemDevices;
  $("stScan").textContent = sm.scannedAt.split(" ")[1] || "agora";
  $("stUpdates").textContent = S.updates ? S.updates.length : "…";
  $("heroTitle").textContent = sm.problemDevices > 0 ? "Encontrámos itens a resolver" : "O seu sistema está saudável";
  $("heroSub").textContent = sm.problemDevices > 0
    ? `${sm.problemDevices} dispositivo(s) com problema e ${sm.totalDrivers} drivers inventariados. Veja as atualizações verificadas disponíveis.`
    : `${sm.totalDrivers} drivers inventariados, sem dispositivos com problemas. A procurar atualizações verificadas…`;
}

// ---------------------------------------------------------------- updates
function renderUpdates() {
  const panel = $("updatesPanel");
  const ups = S.updates || [];
  if (!ups.length) {
    panel.innerHTML = `<div class="empty"><div class="big">✓</div><h3>Está tudo atualizado</h3><p>O Windows Update não tem drivers novos para este sistema.</p></div>`;
    $("btnInstallAll").disabled = true;
    return;
  }
  panel.innerHTML = `<div class="rows">${ups.map((u, i) => `
    <label class="row">
      <input type="checkbox" class="chk up-chk" data-id="${esc(u.id)}" checked>
      <div class="cls-ico">${esc(classCode(u.driverClass))}</div>
      <div class="info">
        <div class="t">${esc(u.title)}</div>
        <div class="m">
          <span>${esc(u.manufacturer || "Fabricante desconhecido")}</span>
          ${u.driverVerDate ? `<span>${esc(u.driverVerDate)}</span>` : ""}
          <span class="badge new">WHQL · verificado</span>
        </div>
      </div>
      <div class="right"><span class="size">${u.sizeMB ? u.sizeMB + " MB" : ""}</span></div>
    </label>`).join("")}</div>`;
  $("btnInstallAll").disabled = false;
}

function selectedUpdateIds() {
  return Array.from(document.querySelectorAll(".up-chk:checked")).map((c) => c.dataset.id);
}

async function installUpdates() {
  const ids = selectedUpdateIds();
  if (!ids.length) { toast("Nada selecionado", "Escolha pelo menos um driver.", "warn"); return; }
  if (!S.isAdmin) {
    await confirmModal("Precisa de administrador",
      "Para instalar drivers, reabra o DriverForge como administrador (clique direito → Executar como administrador). A análise e o backup de leitura não precisam.", "Entendi");
    return;
  }
  const ok = await confirmModal("Atualizar drivers",
    `Vão ser descarregados e instalados ${ids.length} driver(s) da fonte verificada da Microsoft. Recomenda-se criar um ponto de restauro antes. Continuar?`, "Atualizar");
  if (!ok) return;
  $("btnInstallAll").disabled = true;
  toast("A instalar", "A descarregar e instalar os drivers selecionados…");
  try {
    const res = await API.runJob("install", { ids });
    if (res.ok) {
      toast("Drivers instalados", res.rebootRequired ? "Reinicie o PC para concluir." : `${res.installed} driver(s) processado(s).`, "ok");
      setTimeout(doScan, 800);
    } else {
      toast("Falha na instalação", res.error || "Erro desconhecido", "bad");
    }
  } catch (e) { toast("Falha na instalação", e.message, "bad"); }
  finally { $("btnInstallAll").disabled = false; }
}

async function searchUpdates() {
  $("btnSearch").disabled = true;
  $("updatesPanel").innerHTML = `<div class="empty"><div class="spinner" style="margin:0 auto 14px"></div><h3>A procurar na Microsoft…</h3><p>Fonte oficial e verificada. Pode demorar alguns segundos.</p></div>`;
  try {
    const up = await API.runJob("search");
    if (up.ok) { S.updates = up.updates || []; renderUpdates(); updateBadges(); recomputeWithUpdates(); if (S.scan) $("stUpdates").textContent = S.updates.length; }
    else { $("updatesPanel").innerHTML = `<div class="empty"><h3>Não foi possível procurar</h3><p>${esc(up.error || "")}</p></div>`; }
  } catch (e) { toast("Erro", e.message, "bad"); }
  finally { $("btnSearch").disabled = false; }
}

function updateBadges() {
  const n = (S.updates || []).length;
  const c = $("navUpdatesCount");
  c.textContent = n;
  c.classList.toggle("hidden", n === 0);
}

// ---------------------------------------------------------------- drivers table
function renderDrivers() {
  if (!S.scan) return;
  const q = ($("driverSearch").value || "").toLowerCase();
  const f = $("driverFilter").value;
  let list = S.scan.drivers || [];
  if (f === "outdated") list = list.filter((d) => d.outdated);
  else if (f === "unsigned") list = list.filter((d) => d.signed === false);
  if (q) list = list.filter((d) => (d.deviceName + " " + (d.manufacturer || "") + " " + (d.deviceClass || "")).toLowerCase().includes(q));
  $("driversHint").textContent = `${list.length} de ${S.scan.drivers.length}`;
  const rows = $("driversRows");
  if (!list.length) { rows.innerHTML = `<div class="empty"><h3>Sem resultados</h3><p>Ajuste a pesquisa ou o filtro.</p></div>`; return; }
  rows.innerHTML = list.slice(0, 400).map((d) => `
    <div class="row">
      <div class="cls-ico">${esc(classCode(d.deviceClass))}</div>
      <div class="info">
        <div class="t">${esc(d.deviceName)}</div>
        <div class="m">
          <span>${esc(d.manufacturer || d.provider || "—")}</span>
          ${d.driverVersion ? `<span>v${esc(d.driverVersion)}</span>` : ""}
          ${d.driverDate ? `<span>${esc(d.driverDate)}</span>` : ""}
        </div>
      </div>
      <div class="right">
        ${d.outdated ? `<span class="badge old">Antigo</span>` : ""}
        <span class="badge ${d.signed ? "sig" : "unsig"}">${d.signed ? "Assinado" : "Não assinado"}</span>
      </div>
    </div>`).join("");
}

// ---------------------------------------------------------------- backup
async function doBackup() {
  if (!S.isAdmin) { await confirmModal("Precisa de administrador", "O backup de drivers exige privilégios de administrador. Reabra como administrador.", "Entendi"); return; }
  const ok = await confirmModal("Fazer backup dos drivers", "Vão ser exportados todos os drivers de terceiros para uma pasta na sua conta de utilizador. Pode demorar um pouco. Continuar?", "Exportar");
  if (!ok) return;
  $("btnBackup").disabled = true;
  toast("A exportar", "A copiar os pacotes de driver…");
  try {
    const res = await API.runJob("backup");
    if (res.ok) toast("Backup concluído", `${res.count} driver(s) em ${res.destination}`, "ok");
    else toast("Falha no backup", res.error || "", "bad");
  } catch (e) { toast("Falha no backup", e.message, "bad"); }
  finally { $("btnBackup").disabled = false; }
}
async function doRestorePoint() {
  if (!S.isAdmin) { await confirmModal("Precisa de administrador", "Criar um ponto de restauro exige privilégios de administrador. Reabra como administrador.", "Entendi"); return; }
  const ok = await confirmModal("Criar ponto de restauro", "Vai ser criado um ponto de restauro do sistema. Se uma atualização causar problemas, poderá voltar a este estado. Continuar?", "Criar");
  if (!ok) return;
  $("btnRestore").disabled = true;
  toast("A criar", "A criar ponto de restauro do sistema…");
  try {
    const res = await API.runJob("restore-point");
    if (res.ok) toast("Ponto de restauro criado", "O sistema pode ser restaurado a este estado.", "ok");
    else toast("Não foi possível", res.error || "", "bad");
  } catch (e) { toast("Não foi possível", e.message, "bad"); }
  finally { $("btnRestore").disabled = false; }
}

// ---------------------------------------------------------------- app info + OTA
async function loadAppInfo() {
  const r = await API.get("/api/app-info");
  if (!r.ok) return;
  $("appVersion").textContent = "v" + r.version;
  $("aboutVer").textContent = "v" + r.version;
  const a = $("appRepo");
  a.textContent = r.repo; a.href = r.repoUrl;
}

let pendingUpdate = null;
async function checkAppUpdate() {
  const btn = $("btnCheckApp"); btn.disabled = true;
  const box = $("otaResult"); box.classList.add("show"); box.innerHTML = "A procurar no GitHub…";
  try {
    const r = await API.get("/api/app-update");
    if (!r.ok) { box.innerHTML = "Não foi possível verificar: " + esc(r.error || ""); }
    else if (r.updateAvailable) {
      pendingUpdate = r;
      box.innerHTML = `<b>Nova versão ${esc(r.latest)} disponível.</b> Tem instalada a ${esc(r.current)}.`;
      $("btnApplyApp").style.display = "";
    } else {
      box.innerHTML = r.message || `Está na versão mais recente (${esc(r.current)}).`;
      $("btnApplyApp").style.display = "none";
    }
  } catch (e) { box.innerHTML = "Erro: " + esc(e.message); }
  finally { btn.disabled = false; }
}
async function applyAppUpdate() {
  if (!pendingUpdate) return;
  const ok = await confirmModal("Atualizar o DriverForge",
    `Vai transferir e instalar a versão ${pendingUpdate.latest}. O instalador abre e substitui esta versão. Continuar?`, "Atualizar");
  if (!ok) return;
  $("btnApplyApp").disabled = true;
  toast("A transferir", "A obter a nova versão do GitHub…");
  try {
    const res = await API.runJob("app-update", { downloadUrl: pendingUpdate.downloadUrl, assetName: pendingUpdate.assetName });
    if (res.ok && res.updated) toast("Instalador iniciado", res.message, "ok");
    else if (res.ok) toast("Sem atualização", res.message || "", "warn");
    else toast("Falha na atualização", res.error || "", "bad");
  } catch (e) { toast("Falha na atualização", e.message, "bad"); }
  finally { $("btnApplyApp").disabled = false; }
}

async function autoOptimize() {
  if (!S.isAdmin) { await confirmModal("Precisa de administrador", "A otimização automática instala drivers e cria um ponto de restauro — reabra o DriverForge como administrador.", "Entendi"); return; }
  const ok = await confirmModal("Otimizar automaticamente",
    "Vai: 1) criar um ponto de restauro, 2) fazer backup dos drivers, 3) instalar todas as atualizações verificadas. Continuar?", "Otimizar");
  if (!ok) return;
  $("btnOptimize").disabled = true;
  toast("Otimização automática", "A criar restauro, backup e a instalar…");
  try {
    const res = await API.runJob("optimize");
    if (res.ok) {
      const done = (res.steps || []).filter((s) => s.ok).length;
      toast("Otimização concluída", `${done}/3 etapas · ${res.rebootRequired ? "reinicie o PC" : "sem reinício necessário"}`, "ok");
      setTimeout(doScan, 800);
    } else toast("Falha na otimização", res.error || "", "bad");
  } catch (e) { toast("Falha na otimização", e.message, "bad"); }
  finally { $("btnOptimize").disabled = false; }
}

// ---------------------------------------------------------------- limpeza
function fmtBytes(b) {
  if (!b || b < 0) return "0 MB";
  const mb = b / 1048576;
  if (mb >= 1024) return (mb / 1024).toFixed(2) + " GB";
  return mb.toFixed(mb < 10 ? 1 : 0) + " MB";
}
async function cleanScan() {
  const btn = $("btnCleanScan"); btn.disabled = true;
  $("cleanerPanel").innerHTML = `<div class="empty"><div class="spinner" style="margin:0 auto 14px"></div><h3>A analisar…</h3></div>`;
  try {
    const r = await API.runJob("cleaner-scan");
    if (!r.ok) { toast("Erro", r.error || "", "bad"); return; }
    renderCleaner(r);
  } catch (e) { toast("Erro", e.message, "bad"); }
  finally { btn.disabled = false; }
}
function renderCleaner(r) {
  const items = r.items || [];
  $("cleanerPanel").innerHTML = `<div class="clean-summary"><span class="big-n">${fmtBytes(r.totalBytes)}</span><span class="lbl">recuperável no total</span></div>
    <div class="rows">${items.map((it) => `
    <label class="row">
      <input type="checkbox" class="chk clean-chk" data-key="${esc(it.key)}" ${it.locked ? "disabled" : "checked"}>
      <div class="cls-ico">${it.sizeBytes > 0 ? "●" : "○"}</div>
      <div class="info"><div class="t">${esc(it.label)}</div><div class="m"><span>${it.fileCount} ficheiro(s)</span>${it.locked ? '<span class="badge old">precisa de admin</span>' : ""}</div></div>
      <div class="right"><span class="size">${fmtBytes(it.sizeBytes)}</span></div>
    </label>`).join("")}</div>`;
  $("btnCleanRun").disabled = !items.some((i) => !i.locked);
}
function selectedCleanKeys() {
  return Array.from(document.querySelectorAll(".clean-chk:checked")).map((c) => c.dataset.key);
}
async function cleanRun() {
  const keys = selectedCleanKeys();
  if (!keys.length) { toast("Nada selecionado", "Escolha o que limpar.", "warn"); return; }
  const ok = await confirmModal("Limpar ficheiros", "Vão ser removidos ficheiros temporários e caches das categorias selecionadas. Os seus documentos não são afetados. Continuar?", "Limpar");
  if (!ok) return;
  $("btnCleanRun").disabled = true; toast("A limpar", "A remover ficheiros…");
  try {
    const r = await API.runJob("cleaner-clean", { keys });
    if (r.ok) { toast("Limpeza concluída", `${fmtBytes(r.freedBytes)} libertados · ${r.removed} item(ns)`, "ok"); cleanScan(); }
    else toast("Falha na limpeza", r.error || "", "bad");
  } catch (e) { toast("Falha na limpeza", e.message, "bad"); }
  finally { $("btnCleanRun").disabled = false; }
}

// ---------------------------------------------------------------- gestor de arranque
async function startupRefresh() {
  const btn = $("btnStartupRefresh"); btn.disabled = true;
  try {
    const r = await API.get("/api/startup-items");
    const items = r.items || [];
    const panel = $("startupPanel");
    if (!items.length) { panel.innerHTML = '<div class="empty"><h3>Sem programas de arranque</h3></div>'; return; }
    panel.innerHTML = `<div class="rows">${items.map((it) => `
      <div class="row startup-item">
        <div class="cls-ico">${esc((it.name || "?").substring(0, 2).toUpperCase())}</div>
        <div class="info"><div class="t">${esc(it.name)}</div><div class="m"><span>${esc(it.location)}</span><span style="opacity:.7">${esc((it.command || "").substring(0, 60))}</span></div></div>
        <div class="right">
          ${it.needsAdmin ? '<span class="badge old">admin</span>' : ""}
          <span class="switch"><input type="checkbox" class="su-chk" data-id="${esc(it.id)}" ${it.enabled ? "checked" : ""} ${it.needsAdmin ? "disabled" : ""}><span class="slider"></span></span>
        </div>
      </div>`).join("")}</div>`;
    panel.querySelectorAll(".su-chk").forEach((c) => c.addEventListener("change", () => toggleStartupItem(c.dataset.id, c.checked)));
  } catch (e) { toast("Erro", e.message, "bad"); }
  finally { btn.disabled = false; }
}
async function toggleStartupItem(id, enabled) {
  try {
    const r = await API.post("/api/startup/item", { id, enabled });
    if (r.ok) toast("Arranque atualizado", enabled ? "Programa ativado no arranque." : "Programa desativado no arranque.", "ok");
    else { toast("Não foi possível", r.error || "", "warn"); startupRefresh(); }
  } catch (e) { toast("Erro", e.message, "bad"); startupRefresh(); }
}

// ---------------------------------------------------------------- arranque próprio
async function loadStartupStatus() {
  const r = await API.get("/api/startup");
  if (!r.ok) return;
  $("swStartup").checked = r.runAtStartup;
  $("swAdminStartup").checked = r.adminStartup;
  $("swAlwaysAdmin").checked = r.alwaysAdmin;
}
async function setAutostart() {
  const enabled = $("swStartup").checked;
  const admin = $("swAdminStartup").checked;
  const r = await API.post("/api/startup/autostart", { enabled, admin });
  if (r.ok) {
    $("swStartup").checked = r.runAtStartup;
    $("swAdminStartup").checked = r.adminStartup;
    toast("Arranque atualizado", enabled ? "A app vai arrancar com o Windows." : "Arranque automático desativado.", "ok");
  } else { toast("Não foi possível", r.error || "", r.needsAdmin ? "warn" : "bad"); loadStartupStatus(); }
}
async function setAlwaysAdmin() {
  const enabled = $("swAlwaysAdmin").checked;
  const r = await API.post("/api/startup/always-admin", { enabled });
  if (r.ok) toast("Preferência guardada", enabled ? "Vai pedir administrador ao abrir." : "Já não pede administrador ao abrir.", "ok");
  else { toast("Erro", r.error || "", "bad"); loadStartupStatus(); }
}

// ---------------------------------------------------------------- wire
function init() {
  $("nav").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) switchView(b.dataset.view); });
  $("btnScan").onclick = doScan;
  $("btnGotoUpdates").onclick = () => switchView("updates");
  $("btnInstallAll").onclick = installUpdates;
  $("btnSearch").onclick = searchUpdates;
  $("btnBackup").onclick = doBackup;
  $("btnRestore").onclick = doRestorePoint;
  $("driverSearch").addEventListener("input", renderDrivers);
  $("driverFilter").addEventListener("change", renderDrivers);
  $("btnOptimize").onclick = autoOptimize;
  $("btnCheckApp").onclick = checkAppUpdate;
  $("btnApplyApp").onclick = applyAppUpdate;
  $("btnCleanScan").onclick = cleanScan;
  $("btnCleanRun").onclick = cleanRun;
  $("btnSdioGet").onclick = getSdio;
  $("btnSdioOpen").onclick = openSdio;
  $("btnStartupRefresh").onclick = startupRefresh;
  $("swStartup").addEventListener("change", setAutostart);
  $("swAdminStartup").addEventListener("change", setAutostart);
  $("swAlwaysAdmin").addEventListener("change", setAlwaysAdmin);
  loadSystem();
  loadAdmin();
  loadAppInfo();
  loadStartupStatus();
  startupRefresh();
}
document.addEventListener("DOMContentLoaded", init);
