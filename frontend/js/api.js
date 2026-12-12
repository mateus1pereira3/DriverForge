// Cliente da API do DriverForge.
// Janela nativa → ponte pywebview (window.pywebview.api), SEM porta local.
// Modo de recurso (servido por HTTP) → fetch. A interface é a mesma.
const USE_HTTP = location.protocol === "http:" || location.protocol === "https:";

const _ready = new Promise((resolve) => {
  if (USE_HTTP) { resolve(); return; }
  if (window.pywebview && window.pywebview.api) { resolve(); return; }
  window.addEventListener("pywebviewready", () => resolve());
});

const API = {
  async get(path) {
    if (USE_HTTP) { const r = await fetch(path); return r.json(); }
    await _ready;
    return window.pywebview.api.get(path);
  },
  async post(path, body) {
    if (USE_HTTP) {
      const r = await fetch(path, { method: "POST", body: JSON.stringify(body || {}) });
      return r.json();
    }
    await _ready;
    return window.pywebview.api.post(path, body || {});
  },
  async startJob(kind, extra) {
    const r = await this.post("/api/jobs", Object.assign({ kind }, extra || {}));
    if (!r.ok) throw new Error(r.error || "Não foi possível iniciar a tarefa");
    return r.jobId;
  },
  pollJob(jobId, onProgress) {
    return new Promise((resolve, reject) => {
      const tick = async () => {
        try {
          const r = await this.get("/api/jobs/" + jobId);
          if (!r.ok) { reject(new Error(r.error || "Tarefa perdida")); return; }
          const job = r.job;
          if (onProgress) onProgress(job);
          if (job.state === "done") resolve(job.result);
          else if (job.state === "error") reject(new Error((job.result && job.result.error) || "Erro na tarefa"));
          else setTimeout(tick, 700);
        } catch (e) { reject(e); }
      };
      tick();
    });
  },
  async runJob(kind, extra, onProgress) {
    const id = await this.startJob(kind, extra);
    return this.pollJob(id, onProgress);
  },
};
