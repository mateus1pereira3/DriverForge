// Cliente da API local do DriverForge + polling de jobs.
const API = {
  async get(path) {
    const r = await fetch(path);
    return r.json();
  },
  async post(path, body) {
    const r = await fetch(path, { method: "POST", body: JSON.stringify(body || {}) });
    return r.json();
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
