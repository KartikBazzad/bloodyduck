// Runs BloodyDuck's WebAssembly build. The database is a Uint8Array in the same format as a .bdb
// file, so it can be downloaded and opened with the command-line shell.
const RESULT = 1, IMAGE = 2, ERROR = 3;
const text = new TextDecoder(), bytes = new TextEncoder();

export class Engine {
  image = new Uint8Array();

  static async load(source) {
    const engine = new Engine();
    engine.module = await (source instanceof Promise || source instanceof Response
      ? WebAssembly.compileStreaming(source) : WebAssembly.compile(source));
    await engine.#start();
    return engine;
  }

  async #start() {
    const imports = { env: { bduck_emit: (kind, at, len) => {
      this.sink(kind, new Uint8Array(this.wasm.memory.buffer, at >>> 0, len >>> 0).slice());
    }, bduck_clock: () => performance.timeOrigin + performance.now() - new Date().getTimezoneOffset() * 60000 } };
    this.wasm = (await WebAssembly.instantiate(this.module, imports)).exports;
    this.wasm.__wasm_call_ctors?.();
  }

  #put(data) {
    if (!data.length) return 0;
    const at = this.wasm.blood_alloc(data.length, 16) >>> 0;
    if (!at) throw new Error("Out of memory: this result is too large for a browser tab");
    new Uint8Array(this.wasm.memory.buffer, at, data.length).set(data);
    return at;
  }

  /** Runs one or more statements. Returns { results, error, ms }. */
  async run(sql) {
    const out = { results: [], error: null, ms: 0 };
    let next = null;
    this.sink = (kind, data) => {
      if (kind === RESULT) out.results.push(JSON.parse(text.decode(data)));
      else if (kind === IMAGE) next = data;
      else if (kind === ERROR) out.error = text.decode(data);
    };
    const source = bytes.encode(sql);
    try {
      const a = this.#put(this.image), b = this.#put(source);
      const t = performance.now();
      this.wasm.bduck_run(a, this.image.length, b, source.length);
      out.ms = performance.now() - t;
      if (a) this.wasm.blood_free(a, this.image.length);
      if (b) this.wasm.blood_free(b, source.length);
    } catch (e) {
      // A trap leaves the instance unusable; the saved image is still the last good database.
      out.error ??= `The engine stopped: ${e.message}`;
      next = null;
      await this.#start();
    }
    if (next && !out.error) this.image = next;
    return out;
  }
}
