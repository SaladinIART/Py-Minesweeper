// Talks to the two Python workers.

class Client {
  constructor(file) {
    this.file = file;
    this.worker = null;
  }

  start() {
    if (this.worker) return this.whenReady;
    const worker = new Worker(new URL(this.file, import.meta.url), { type: "module" });
    this.worker = worker;
    this.waiting = new Map();
    this.nextId = 1;
    this.whenReady = new Promise((resolve, reject) => {
      const fail = (error) => {
        reject(new Error(error));
        for (const w of this.waiting.values()) w.reject(new Error(error));
        if (this.worker === worker) this.worker = null;
        worker.terminate();
      };
      worker.onerror = (e) => fail(e.message || "worker");
      worker.onmessage = ({ data }) => {
        if ("ready" in data) return data.ready ? resolve() : fail(data.error);
        const w = this.waiting.get(data.id);
        this.waiting.delete(data.id);
        if (w) data.ok ? w.resolve(data.data) : w.reject(new Error(data.error));
      };
    });
    this.whenReady.catch(() => {});
    return this.whenReady;
  }

  async call(op, ...args) {
    await this.start();
    return new Promise((resolve, reject) => {
      const id = this.nextId++;
      this.waiting.set(id, { resolve, reject });
      this.worker.postMessage({ id, op, args });
    });
  }

  // Stops the worker if the answer takes too long. The next call starts a new one.
  async callWithin(ms, op, ...args) {
    await this.start();
    let timer;
    const late = new Promise((_, reject) => {
      timer = setTimeout(() => {
        this.stop();
        reject(new Error("timeout"));
      }, ms);
    });
    try {
      return await Promise.race([this.call(op, ...args), late]);
    } finally {
      clearTimeout(timer);
    }
  }

  stop() {
    const old = this.worker;
    this.worker = null;
    if (!old) return;
    old.terminate();
    for (const w of this.waiting.values()) w.reject(new Error("stopped"));
  }
}

export const engine = new Client("./worker.js");
export const sandbox = new Client("./bot-worker.js");
