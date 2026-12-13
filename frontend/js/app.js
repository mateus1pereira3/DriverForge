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
  if (name === "updates" && S.pro && !S.sdioLoaded) { S.sdioLoaded = true; loadSdio(); }
  if (name === "repairs" && S.pro && !S.diagLoaded) { runDiag(); loadSensors(); loadBackups(); }
  if (name === "gamer" && S.pro && !S.gmLoaded) { S.gmLoaded = true; gmLoad(); }
}

// ---------------------------------------------------------- fonte open source (SDIO)
async function loadSdio() {
  try {
    const r = await API.get("/api/source/opensource");
    if (!r || !r.ok) return;
    $("sdioVer").textContent = r.version ? ("v" + r.version) : (r.ready ? "pronto" : "disponível");
  } catch (e) {
    $("sdioVer").textContent = "indisponível";
  }
}
async function updateFromBank() {
  const ok = await confirmModal(
    "Atualizar pelo banco open source",
    "O DriverForge vai usar o banco open source dentro da app (sem abrir outro programa): cria um ponto de restauro, transfere só os driverpacks que este PC precisa e instala os drivers em falta ou melhores. Os packs são da comunidade e não têm verificação WHQL da Microsoft. Pode demorar e consumir dados. Continuar?",
    "Atualizar agora");
  if (!ok) return;
  $("btnSdioUpdate").disabled = true;
  $("sdioMsg").textContent = "";
  $("sdioBar").classList.remove("hidden");
  $("sdioBarMsg").textContent = "A preparar o banco open source…";
  try {
    const res = await API.runJob("opensource-update", null, (j) => { $("sdioBarMsg").textContent = j.message; });
    if (res && res.ok) {
      $("sdioMsg").textContent = (res.message || "Concluído.") + (res.detail ? ("\n\n" + res.detail) : "");
      toast("Banco open source", res.message || "Atualização concluída.", "ok");
    } else {
      $("sdioMsg").textContent = ((res && res.error) || "Falha na atualização.")
        + (res && res.detail ? ("\n\n" + res.detail) : "");
      toast("Não foi possível atualizar", (res && res.error) || "", "bad");
    }
  } catch (e) {
    $("sdioMsg").textContent = e.message || "Erro.";
    toast("Erro", e.message || "", "bad");
  } finally {
    $("sdioBar").classList.add("hidden");
    $("btnSdioUpdate").disabled = false;
  }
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
    if (!res || !res.ok) { throw new Error((res && res.driversError) || "A análise falhou."); }
    S.scan = res;
    $("gauge").classList.remove("scanning");
    renderDashboard();
    renderDrivers();
    if (res.summary && res.summary.devicesFailed) {
      toast("Dispositivos não lidos", "Não foi possível verificar os dispositivos com problema.", "warn");
    }
    // Encadeia a procura real na Microsoft.
    $("scanMsg").textContent = "A procurar drivers verificados na Microsoft…";
    try {
      const up = await API.runJob("search");
      if (up.ok) {
        S.updates = up.updates || [];
        renderUpdates(); updateBadges(); recomputeWithUpdates();
        $("stUpdates").textContent = S.updates.length;
        updateHero();
      } else {
        $("stUpdates").textContent = "—";
        toast("Procura de atualizações indisponível", up.error || "Windows Update não respondeu", "warn");
      }
    } catch (e) { $("stUpdates").textContent = "—"; toast("Procura de atualizações falhou", e.message, "warn"); }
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

function updateHero() {
  if (!S.scan) return;
  const sm = S.scan.summary;
  const n = (S.updates || []).length;
  const probs = sm.problemDevices || 0;
  if (probs > 0) {
    $("heroTitle").textContent = "Encontrámos itens a resolver";
    $("heroSub").textContent = `${probs} dispositivo(s) com problema`
      + (n ? ` e ${n} atualização(ões) verificada(s) disponível(is).` : ".");
  } else if (n > 0) {
    $("heroTitle").textContent = `${n} atualização(ões) disponível(is)`;
    $("heroSub").textContent = `${sm.totalDrivers} drivers inventariados. Há `
      + `${n} driver(s) com versão verificada mais recente na Microsoft.`;
  } else {
    $("heroTitle").textContent = "O seu sistema está saudável";
    $("heroSub").textContent = `${sm.totalDrivers} drivers inventariados, `
      + "sem atualizações pendentes.";
  }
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
    if (up.ok) { S.updates = up.updates || []; renderUpdates(); updateBadges(); recomputeWithUpdates(); if (S.scan) { $("stUpdates").textContent = S.updates.length; updateHero(); } }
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
    const res = await API.runJob("app-update");  // URL e hash vêm só do GitHub (C5)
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
      <input type="checkbox" class="chk clean-chk" data-key="${esc(it.key)}" ${it.locked ? "disabled" : (it.key === "recycle" ? "" : "checked")}>
      <div class="cls-ico">${it.sizeBytes > 0 ? "●" : "○"}</div>
      <div class="info"><div class="t">${esc(it.label)}</div><div class="m"><span>${it.fileCount} ficheiro(s)</span>${it.locked ? '<span class="badge old">precisa de admin</span>' : ""}${it.key === "recycle" ? '<span class="badge old">apaga definitivamente</span>' : ""}</div></div>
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
  const msg = keys.includes("recycle")
    ? "Vão ser removidos ficheiros temporários e caches. Escolheu também esvaziar a Reciclagem — isso apaga DEFINITIVAMENTE o que lá está e não pode ser recuperado. Continuar?"
    : "Vão ser removidos ficheiros temporários e caches das categorias selecionadas. Os seus documentos não são afetados. Continuar?";
  const ok = await confirmModal("Limpar ficheiros", msg, "Limpar");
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
          ${it.needsAdmin && !S.isAdmin ? '<span class="badge old">admin</span>' : ""}
          <label class="switch"><input type="checkbox" class="su-chk" data-id="${esc(it.id)}" ${it.enabled ? "checked" : ""} ${it.needsAdmin && !S.isAdmin ? "disabled" : ""}><span class="slider"></span></label>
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
    else toast("Não foi possível", r.error || "", r.needsAdmin ? "warn" : "bad");
  } catch (e) { toast("Erro", e.message, "bad"); }
  startupRefresh();  // recarrega sempre: ids e estado ficam coerentes com o Windows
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

// ---------------------------------------------------------- licença / planos
function applyTier(pro) {
  S.pro = !!pro;
  document.querySelectorAll(".pro-only").forEach((el) => { el.style.display = pro ? "" : "none"; });
  document.querySelectorAll('.nav button[data-pro]').forEach((b) => { b.style.display = pro ? "" : "none"; });
}
async function loadLicense() {
  try {
    const r = await API.get("/api/license");
    if (!r || !r.ok) return;
    const plan = (r.plan || "basic").toUpperCase();
    $("planBadge").textContent = plan;
    $("planBadge").className = "plan-badge " + (r.pro ? (r.plan === "vip" ? "vip" : "pro") : "basic");
    $("licPlan").textContent = r.pro ? plan : "Basic";
    applyTier(r.pro);
    if (r.activated) {
      $("licForm").style.display = "none";
      $("licActive").style.display = "";
      $("licBasicNote").style.display = "none";
      $("licEmailRow").style.display = r.email ? "" : "none";
      $("licEmail").textContent = r.email || "—";
      $("licExpRow").style.display = "";
      $("licExp").textContent = r.exp === "lifetime" ? "Vitalícia" : (r.exp || "—");
      $("licMsg").textContent = "";
    } else {
      $("licForm").style.display = "";
      $("licActive").style.display = "none";
      $("licBasicNote").style.display = "";
      $("licEmailRow").style.display = "none";
      $("licExpRow").style.display = "none";
      $("licMsg").textContent = r.reason || "";
    }
  } catch (e) { /* mantém Basic */ }
}
async function activateLicense() {
  const key = $("licKey").value.trim();
  if (!key) { $("licMsg").textContent = "Cole a sua chave."; return; }
  $("btnLicActivate").disabled = true;
  $("licMsg").textContent = "A validar…";
  try {
    const r = await API.post("/api/license/activate", { key });
    if (r && r.ok) {
      toast("Licença ativada", (r.plan || "").toUpperCase() + " desbloqueada.", "ok");
      $("licKey").value = "";
      await loadLicense();
    } else {
      $("licMsg").textContent = (r && r.error) || "Licença inválida.";
    }
  } catch (e) { $("licMsg").textContent = e.message || "Erro."; }
  finally { $("btnLicActivate").disabled = false; }
}
async function removeLicense() {
  const ok = await confirmModal("Remover licença",
    "A app volta ao plano Basic (só atualizações pela Microsoft). Continuar?", "Remover");
  if (!ok) return;
  try { await API.post("/api/license/deactivate", {}); } catch (e) {}
  toast("Licença removida", "Voltou ao plano Basic.", "");
  switchView("dash");
  await loadLicense();
}

// ---------------------------------------------------------- Microsoft Update Catalog
async function catalogSearch() {
  const q = $("catQuery").value.trim();
  if (!q) { toast("Indique um dispositivo", "Escreva um nome ou Hardware ID.", ""); return; }
  $("btnCatSearch").disabled = true;
  $("catRows").innerHTML = '<div class="empty"><div class="spinner"></div><p>A procurar no catálogo…</p></div>';
  try {
    const r = await API.runJob("catalog-search", { query: q });
    if (!r || !r.ok) { $("catRows").innerHTML = `<div class="empty"><p>${esc((r && r.error) || "Sem resultados.")}</p></div>`; return; }
    if (!r.results.length) { $("catRows").innerHTML = '<div class="empty"><p>Nada encontrado no catálogo para esse termo.</p></div>'; return; }
    S.catResults = r.results;
    $("catRows").innerHTML = r.results.map((d, i) => `
      <div class="row">
        <div class="info">
          <div class="t">${esc(d.title)}</div>
          <div class="m"><span>${esc(d.classification)}</span><span>${esc(d.updated)}</span>${d.version && d.version !== "n/a" ? "<span>v" + esc(d.version) + "</span>" : ""}${d.size ? "<span>" + esc(d.size) + "</span>" : ""}</div>
        </div>
        <div class="right"><button class="btn btn-ghost btn-sm" data-cat="${i}">Instalar</button></div>
      </div>`).join("");
    $("catRows").querySelectorAll("[data-cat]").forEach((b) => { b.onclick = () => catalogInstall(+b.dataset.cat, b); });
  } catch (e) {
    $("catRows").innerHTML = `<div class="empty"><p>${esc(e.message || "Erro na pesquisa.")}</p></div>`;
  } finally { $("btnCatSearch").disabled = false; }
}
async function catalogInstall(i, btn) {
  const d = (S.catResults || [])[i];
  if (!d) return;
  const ok = await confirmModal("Instalar do catálogo",
    `Instalar “${d.title}” a partir do Microsoft Update Catalog? É um driver assinado (WHQL). Requer administrador.`, "Instalar");
  if (!ok) return;
  btn.disabled = true; btn.textContent = "A instalar…";
  try {
    const r = await API.runJob("catalog-install", { id: d.id, title: d.title });
    if (r && r.ok) { toast("Catálogo Microsoft", r.message || "Instalado.", "ok"); btn.textContent = "Concluído"; }
    else { toast("Não foi possível instalar", (r && r.error) || "", "bad"); btn.disabled = false; btn.textContent = "Instalar"; }
  } catch (e) { toast("Erro", e.message || "", "bad"); btn.disabled = false; btn.textContent = "Instalar"; }
}

// ---------------------------------------------------------- reparações
const BSOD = {
  "0x0000000A": ["IRQL_NOT_LESS_OR_EQUAL", "Um driver acedeu a memória inválida", "Atualize ou reponha drivers (rede, chipset)."],
  "0x0000001E": ["KMODE_EXCEPTION_NOT_HANDLED", "Driver ou núcleo do Windows", "Atualize drivers; verifique ficheiros do sistema."],
  "0x0000003B": ["SYSTEM_SERVICE_EXCEPTION", "Driver ou serviço do sistema (gráfica é comum)", "Atualize o driver da gráfica e do chipset; corra SFC/DISM."],
  "0x0000004E": ["PFN_LIST_CORRUPT", "Memória RAM corrompida", "Teste a RAM (mdsched.exe)."],
  "0x00000050": ["PAGE_FAULT_IN_NONPAGED_AREA", "Memória RAM ou um driver", "Teste a RAM; atualize drivers."],
  "0x0000007B": ["INACCESSIBLE_BOOT_DEVICE", "Driver de armazenamento / arranque", "Verifique o driver de armazenamento e o disco."],
  "0x0000007E": ["SYSTEM_THREAD_EXCEPTION_NOT_HANDLED", "Um driver lançou uma exceção (gráfica é comum)", "Atualize ou reponha o driver da gráfica."],
  "0x0000009F": ["DRIVER_POWER_STATE_FAILURE", "Um driver não respondeu ao suspender/retomar", "Atualize drivers de gráfica, USB e rede."],
  "0x000000C2": ["BAD_POOL_CALLER", "Driver a gerir mal a memória", "Atualize drivers."],
  "0x000000D1": ["DRIVER_IRQL_NOT_LESS_OR_EQUAL", "Driver (frequentemente de rede)", "Atualize o driver de rede / Wi-Fi."],
  "0x000000EF": ["CRITICAL_PROCESS_DIED", "Um processo crítico do Windows terminou", "Corra SFC/DISM; verifique drivers e disco."],
  "0x00000116": ["VIDEO_TDR_ERROR", "A placa gráfica deixou de responder", "Atualize o driver da gráfica; verifique as temperaturas."],
  "0x00000117": ["VIDEO_TDR_TIMEOUT_DETECTED", "A gráfica bloqueou", "Atualize o driver da gráfica."],
  "0x00000119": ["VIDEO_SCHEDULER_INTERNAL_ERROR", "Erro no escalonador da gráfica", "Atualize ou reponha o driver da gráfica."],
  "0x00000124": ["WHEA_UNCORRECTABLE_ERROR", "HARDWARE — CPU, RAM, alimentação ou overclock", "Verifique temperaturas e RAM; retire qualquer overclock."],
  "0x00000133": ["DPC_WATCHDOG_VIOLATION", "Driver ou firmware do SSD", "Atualize drivers e o firmware do SSD."],
};
function bsodCause(code) {
  if (!code) return null;
  const k = code.toUpperCase().replace(/^0X/, "0x");
  return BSOD[k] || [k, "Causa não catalogada", "Atualize os drivers e verifique os ficheiros do sistema (SFC)."];
}
async function runDiag() {
  $("btnDiag").disabled = true;
  $("diagPanel").innerHTML = '<div class="empty"><div class="spinner" style="margin:0 auto 14px"></div><h3>A vasculhar o sistema…</h3></div>';
  try {
    const r = await API.runJob("repair-scan");
    if (!r || !r.ok) { $("diagPanel").innerHTML = `<div class="empty"><p>${esc((r && r.error) || "Não foi possível diagnosticar.")}</p></div>`; return; }
    renderDiag(r);
  } catch (e) { $("diagPanel").innerHTML = `<div class="empty"><p>${esc(e.message || "Erro.")}</p></div>`; }
  finally { $("btnDiag").disabled = false; S.diagLoaded = true; }
}
function renderDiag(r) {
  const md = r.minidumps || {}, bugs = r.bugchecks || [], kp = r.unexpectedShutdowns || 0;
  const cats = r.categories || {};
  const bsodBad = bugs.length > 0 || (md.count || 0) > 0;
  const devBad = (arr) => (arr || []).some((d) => !d.ok);
  const devList = (arr) => ((arr || []).map((d) =>
    `<span class="chip${d.ok ? "" : " bad"}">${esc(d.name)}${d.ok ? "" : " ⚠"}</span>`).join(" ")
    || '<span class="muted">nenhum</span>');
  $("diagPanel").innerHTML = `
    <div class="diag-grid">
      <div class="diag-stat ${bsodBad ? "warn" : "ok"}"><div class="n">${bugs.length}</div><div class="l">ecrãs azuis (BSOD) registados</div></div>
      <div class="diag-stat ${kp > 0 ? "warn" : "ok"}"><div class="n">${kp}</div><div class="l">encerramentos inesperados</div></div>
      <div class="diag-stat"><div class="n">${md.count || 0}</div><div class="l">minidumps${md.latest ? ` · último ${esc(md.latest)}` : ""}</div></div>
    </div>
    ${bugs.length ? (() => {
      const counts = {};
      bugs.forEach((b) => { if (b.code) counts[b.code] = (counts[b.code] || 0) + 1; });
      const top = Object.keys(counts).sort((a, z) => counts[z] - counts[a])[0];
      const tc = bsodCause(top);
      const culprit = tc ? `<div class="diag-culprit"><div class="t">Causa mais provável</div><div class="c">${esc(tc[1])}</div><div class="code">${esc(top)} · ${esc(tc[0])}</div><div class="fix">→ ${esc(tc[2])}</div></div>` : "";
      const rows = bugs.slice(0, 6).map((b) => {
        const c = bsodCause(b.code);
        return `<div class="diag-row"><b>${esc(b.time)}</b><span>${b.code ? `<code>${esc(b.code)}</code> ` : ""}${c ? esc(c[0]) : esc(b.detail)}</span></div>`;
      }).join("");
      return culprit + `<div class="diag-list"><h4>Ecrãs azuis recentes</h4>${rows}</div>`;
    })() : '<p class="muted" style="padding:10px 2px">Sem ecrãs azuis recentes no registo. ✓</p>'}
    ${(bugs.length && !r.dumpEnabled) ? '<p class="diag-tip">O registo detalhado de ecrãs azuis está desligado. <button class="btn btn-ghost btn-sm" id="btnEnableDumps">Ativar registo</button> para que o próximo BSOD guarde um minidump analisável.</p>' : ""}
    ${(bugs.length && r.dumpEnabled && (md.count || 0) === 0) ? '<p class="muted" style="padding:4px 2px 10px">Registo de BSOD ativo, mas ainda não há minidumps (podem ter sido limpos). O próximo ecrã azul deixará um ficheiro para análise detalhada.</p>' : ""}
    <div class="diag-devs">
      <div class="dev-cat ${devBad(cats.sound) ? "bad" : ""}"><h4>Som</h4>${devList(cats.sound)}</div>
      <div class="dev-cat ${devBad(cats.display) ? "bad" : ""}"><h4>Gráfica</h4>${devList(cats.display)}</div>
      <div class="dev-cat ${devBad(cats.network) ? "bad" : ""}"><h4>Rede</h4>${devList(cats.network)}</div>
    </div>
    ${bsodBad ? '<p class="diag-tip">Com ecrãs azuis recentes, comece por <b>Verificar ficheiros do sistema</b> e atualize os drivers (separador Atualizações). Drivers de gráfica desatualizados são a causa mais comum.</p>' : ""}`;
  const be = $("btnEnableDumps");
  if (be) be.onclick = () => fixRepair("repair-enable-dumps", be);
}
async function fixRepair(kind, btn, confirmMsg) {
  if (confirmMsg) { const ok = await confirmModal("Reparar", confirmMsg, "Reparar"); if (!ok) return; }
  if (!S.isAdmin) {
    await confirmModal("Precisa de administrador",
      "Para reparar, reabra o DriverForge como administrador (clique direito → Executar como administrador).", "Entendi");
    return;
  }
  const prev = btn.textContent; btn.disabled = true; btn.textContent = "A reparar…";
  $("repairMsg").textContent = "A trabalhar…";
  try {
    const r = await API.runJob(kind, null, (j) => { $("repairMsg").textContent = j.message || ""; });
    if (r && r.ok) {
      $("repairMsg").textContent = (r.message || "Concluído.") + (r.detail ? ("\n\n" + r.detail) : "");
      toast("Reparação", r.message || "Concluído.", "ok");
      if (S.diagLoaded) runDiag();
    } else {
      $("repairMsg").textContent = (r && r.error) || "Não foi possível.";
      toast("Não foi possível", (r && r.error) || "", r && r.needsAdmin ? "warn" : "bad");
    }
  } catch (e) { $("repairMsg").textContent = e.message || "Erro."; toast("Erro", e.message || "", "bad"); }
  finally { btn.disabled = false; btn.textContent = prev; }
}

// --- temperaturas / sensores ---
async function loadSensors() {
  const el = $("sensorsBox"); if (!el) return;
  if ($("btnSensors")) $("btnSensors").disabled = true;
  try {
    const r = await API.runJob("sensors");
    if (!r || !r.ok) { el.innerHTML = '<p class="muted">Não foi possível ler os sensores.</p>'; return; }
    const g = r.gpu;
    const gauge = (label, val, unit, warn) =>
      `<div class="sensor${val != null && warn && val >= warn ? " hot" : ""}"><div class="sv">${val == null ? "n/d" : esc(String(val)) + unit}</div><div class="sl">${esc(label)}</div></div>`;
    el.innerHTML =
      (g ? gauge("GPU " + g.name.replace(/NVIDIA GeForce /i, ""), g.temp, "°C", 80) : gauge("GPU", null, "", 0))
      + (g ? gauge("GPU carga", g.load, "%", null) : "")
      + (g ? gauge("VRAM", Math.round(g.memUsed / g.memTotal * 100), "%", null) : "")
      + gauge("CPU temp", r.cpuTemp, "°C", 85)
      + gauge("CPU carga", r.cpuLoad, "%", null)
      + gauge("RAM", r.ramPct, "%", 90);
    $("sensorsNote").style.display = (r.cpuTemp == null) ? "block" : "none";
  } catch (e) { el.innerHTML = `<p class="muted">${esc(e.message || "Erro.")}</p>`; }
  finally { if ($("btnSensors")) $("btnSensors").disabled = false; }
}

// --- reverter driver (cópia e restauro) ---
async function loadBackups() {
  const el = $("backupList"); if (!el) return;
  try {
    const r = await API.runJob("driver-list-backups");
    const bk = (r && r.backups) || [];
    if (!bk.length) { el.innerHTML = '<p class="muted">Ainda não há cópias de segurança. Crie uma antes de atualizar drivers para poder reverter.</p>'; return; }
    el.innerHTML = bk.map((b) =>
      `<div class="bk-row"><div><b>${esc(b.date || b.name)}</b><span class="muted"> · ${b.count} drivers</span></div><button class="btn btn-ghost btn-sm" data-restore="${esc(b.path)}">Reverter para esta</button></div>`).join("");
    el.querySelectorAll("[data-restore]").forEach((btn) => { btn.onclick = () => restoreBackup(btn.getAttribute("data-restore"), btn); });
  } catch (e) { el.innerHTML = `<p class="muted">${esc(e.message || "Erro.")}</p>`; }
}
async function backupDrivers() {
  if (!S.isAdmin) { await confirmModal("Precisa de administrador", "Para copiar os drivers, reabra o DriverForge como administrador.", "Entendi"); return; }
  const b = $("btnBackupNow"); const prev = b.textContent; b.disabled = true; b.textContent = "A copiar…";
  try {
    const r = await API.runJob("driver-backup");
    if (r && r.ok) { toast("Cópia criada", `${r.count} drivers guardados.`, "ok"); loadBackups(); }
    else toast("Não foi possível", (r && r.error) || "", "bad");
  } catch (e) { toast("Erro", e.message || "", "bad"); }
  finally { b.disabled = false; b.textContent = prev; }
}
async function restoreBackup(path, btn) {
  const ok = await confirmModal("Reverter drivers", "Vai reinstalar os drivers desta cópia de segurança — útil quando uma atualização recente causou problemas. Continuar?", "Reverter");
  if (!ok) return;
  if (!S.isAdmin) { await confirmModal("Precisa de administrador", "Reabra o DriverForge como administrador para reverter.", "Entendi"); return; }
  const prev = btn.textContent; btn.disabled = true; btn.textContent = "A reverter…";
  try {
    const r = await API.runJob("driver-restore", { path });
    if (r && r.ok) toast("Reversão concluída", `${r.installed} de ${r.total} drivers reinstalados. Reinicie o PC.`, "ok");
    else toast("Não foi possível", (r && r.error) || "", "bad");
  } catch (e) { toast("Erro", e.message || "", "bad"); }
  finally { btn.disabled = false; btn.textContent = prev; }
}

// ---------------------------------------------------------- drivers dos fabricantes
async function vendorScan() {
  const btn = $("btnVendorScan"); const prev = btn.textContent; btn.disabled = true; btn.textContent = "A procurar…";
  $("vendorPanel").innerHTML = '<div class="empty"><div class="spinner" style="margin:0 auto 14px"></div><h3>A procurar drivers do seu hardware…</h3></div>';
  try {
    const r = await API.runJob("vendor-scan");
    const items = (r && r.items) || [];
    if (!items.length) { $("vendorPanel").innerHTML = '<div class="empty"><p>Não foram encontrados dispositivos de gráfica, som ou rede.</p></div>'; return; }
    $("vendorPanel").innerHTML = items.map((it, i) => {
      const m = it.match;
      const right = m
        ? `<div class="src-actions"><button class="btn btn-primary btn-sm" data-vi="${i}">Instalar</button></div>`
        : '<div class="src-actions"><span class="muted">sem atualização</span></div>';
      const desc = m
        ? esc(m.title) + (m.version ? ` · v${esc(m.version)}` : "") + (m.updated ? ` · ${esc(m.updated)}` : "")
        : "Já no driver do Windows ou sem driver dedicado no catálogo.";
      return `<div class="src"><div class="src-ic"><span class="vcat">${esc(it.categoryLabel)}</span></div>
        <div class="src-main"><div class="src-name">${esc(it.device)}</div><div class="src-desc">${desc}</div></div>${right}</div>`;
    }).join("");
    $("vendorPanel").querySelectorAll("[data-vi]").forEach((b) => { b.onclick = () => vendorInstall(items[+b.getAttribute("data-vi")], b); });
  } catch (e) { $("vendorPanel").innerHTML = `<div class="empty"><p>${esc(e.message || "Erro.")}</p></div>`; }
  finally { btn.disabled = false; btn.textContent = prev; }
}
async function vendorInstall(it, btn) {
  if (!it || !it.match) return;
  const ok = await confirmModal("Instalar driver", `Instalar «${it.match.title}» para ${it.device}?`, "Instalar");
  if (!ok) return;
  const prev = btn.textContent; btn.disabled = true; btn.textContent = "A instalar…";
  try {
    const r = await API.runJob("catalog-install", { id: it.match.id, title: it.match.title });
    if (r && r.ok) { toast("Driver instalado", it.device, "ok"); btn.textContent = "Instalado ✓"; }
    else { toast("Não foi possível", (r && r.error) || "", "bad"); btn.disabled = false; btn.textContent = prev; }
  } catch (e) { toast("Erro", e.message || "", "bad"); btn.disabled = false; btn.textContent = prev; }
}

// ---------------------------------------------------------- modo gamer
const GM = [
  { key: "power", label: "Plano de energia máximo", desc: "Desempenho máximo em vez de equilibrado." },
  { key: "gamemode", label: "Modo de Jogo do Windows", desc: "Prioriza o jogo e evita interrupções." },
  { key: "gamedvr", label: "Desligar gravação em 2.º plano", desc: "Menos overhead da Game Bar." },
  { key: "visualfx", label: "Efeitos visuais para desempenho", desc: "Reduz animações do Windows." },
  { key: "notifications", label: "Silenciar notificações", desc: "Sem toasts a interromper o jogo." },
  { key: "nosleep", label: "Não suspender durante o jogo", desc: "Ecrã e PC não adormecem." },
  { key: "network", label: "Otimizar rede (menos lag)", desc: "Desativa o Nagle nas ligações." },
  { key: "pauseupdate", label: "Pausar Windows Update", desc: "Sem downloads a competir pela rede." },
];
async function gmLoad() {
  gmGpu();
  try { renderGm(await API.runJob("gamemode-status")); }
  catch (e) { $("gmToggles").innerHTML = `<p class="muted">${esc(e.message || "Erro.")}</p>`; }
}
function renderGm(r) {
  const st = (r && r.state) || {}, admin = r && r.isAdmin, adminKeys = (r && r.adminKeys) || [];
  $("gmToggles").innerHTML = GM.map((g) => {
    const on = !!st[g.key], needsAdmin = adminKeys.includes(g.key) && !admin;
    return `<div class="gm-item${needsAdmin ? " locked" : ""}">
      <div class="gm-txt"><div class="gm-l">${esc(g.label)}${adminKeys.includes(g.key) ? ' <span class="gm-adm">admin</span>' : ""}</div><div class="gm-d">${esc(g.desc)}</div></div>
      <span class="switch"><input type="checkbox" data-gm="${g.key}"${on ? " checked" : ""}${needsAdmin ? " disabled" : ""}><span class="slider"></span></span>
    </div>`;
  }).join("");
  $("gmToggles").querySelectorAll("[data-gm]").forEach((c) => { c.onchange = () => gmToggle(c.getAttribute("data-gm"), c.checked); });
}
async function gmToggle(key, on) {
  try {
    const r = await API.runJob("gamemode-set", { key, on });
    if (!r || !r.ok) { toast("Não foi possível", (r && r.error) || "", r && r.needsAdmin ? "warn" : "bad"); gmLoad(); return; }
    renderGm(r);
  } catch (e) { toast("Erro", e.message || "", "bad"); gmLoad(); }
}
async function gmBulk(job, btn, busy) {
  const prev = btn.textContent; btn.disabled = true; btn.textContent = busy;
  try { const r = await API.runJob(job); if (r) { renderGm(r); if (r.message) toast("Modo Gamer", r.message, "ok"); } }
  catch (e) { toast("Erro", e.message || "", "bad"); }
  finally { btn.disabled = false; btn.textContent = prev; }
}
async function gmAction(job, btn) {
  const prev = btn.textContent; btn.disabled = true; btn.textContent = "A trabalhar…"; $("gmMsg").textContent = "";
  try {
    const r = await API.runJob(job);
    $("gmMsg").textContent = (r && (r.message || r.error)) || "";
    if (r && r.ok) toast("Modo Gamer", r.message || "Concluído.", "ok");
  } catch (e) { toast("Erro", e.message || "", "bad"); }
  finally { btn.disabled = false; btn.textContent = prev; }
}
async function gmGpu() {
  try {
    const r = await API.runJob("gamemode-gpu");
    const g = r && r.gpu;
    const gauge = (label, val, unit, warn) => `<div class="sensor${val != null && warn && val >= warn ? " hot" : ""}"><div class="sv">${val == null ? "n/d" : esc(String(val)) + unit}</div><div class="sl">${esc(label)}</div></div>`;
    $("gmGpu").innerHTML = g
      ? gauge("GPU " + g.name.replace(/NVIDIA GeForce /i, ""), g.temp, "°C", 80) + gauge("Carga", g.load, "%", null) + gauge("VRAM", Math.round(g.memUsed / g.memTotal * 100), "%", null) + gauge("RAM", r.ramPct, "%", 90)
      : '<p class="muted">Sem leitura de GPU.</p>';
  } catch (e) { $("gmGpu").innerHTML = ""; }
}

// ---------------------------------------------------------------- wire
async function init() {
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
  $("btnSdioUpdate").onclick = updateFromBank;
  $("btnStartupRefresh").onclick = startupRefresh;
  $("btnCatSearch").onclick = catalogSearch;
  $("catQuery").addEventListener("keydown", (e) => { if (e.key === "Enter") catalogSearch(); });
  $("btnLicActivate").onclick = activateLicense;
  $("btnLicRemove").onclick = removeLicense;
  $("btnDiag").onclick = runDiag;
  $("btnFixSystem").onclick = () => fixRepair("repair-system", $("btnFixSystem"),
    "Vai verificar e reparar os ficheiros do sistema (SFC + DISM). Pode demorar vários minutos — não interrompa. Continuar?");
  $("btnFixSound").onclick = () => fixRepair("repair-sound", $("btnFixSound"));
  $("btnFixGraphics").onclick = () => fixRepair("repair-graphics", $("btnFixGraphics"),
    "Vai reiniciar o adaptador gráfico. O ecrã pode piscar ou ficar preto por instantes. Continuar?");
  $("btnFixNetwork").onclick = () => fixRepair("repair-network", $("btnFixNetwork"),
    "Vai repor a rede (Winsock/IP), limpar o DNS e renovar o IP. A ligação cai por momentos e convém reiniciar depois. Continuar?");
  $("btnSensors").onclick = loadSensors;
  $("btnBackupNow").onclick = backupDrivers;
  $("btnVendorScan").onclick = vendorScan;
  $("btnGmApply").onclick = () => gmBulk("gamemode-apply", $("btnGmApply"), "A ativar…");
  $("btnGmRevert").onclick = () => gmBulk("gamemode-revert", $("btnGmRevert"), "A repor…");
  $("btnGmClean").onclick = () => gmAction("gamemode-clean", $("btnGmClean"));
  $("btnGmFree").onclick = () => gmAction("gamemode-freemem", $("btnGmFree"));
  $("swStartup").addEventListener("change", setAutostart);
  $("swAdminStartup").addEventListener("change", setAutostart);
  $("swAlwaysAdmin").addEventListener("change", setAlwaysAdmin);
  loadSystem();
  loadAdmin();
  loadAppInfo();
  await loadLicense();
  loadStartupStatus();
  if (S.pro) startupRefresh();
}
document.addEventListener("DOMContentLoaded", init);
