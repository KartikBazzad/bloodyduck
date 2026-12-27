// Keeps the engine off the page's main thread, so a slow query never freezes typing.
import { Engine } from "./engine.js";
const ready = Engine.load(fetch(new URL("./bloodyduck.wasm", import.meta.url)));
onmessage = async ({ data }) => {
  try {
    const engine = await ready;
    if (data.image) engine.image = data.image;
    const before = engine.image;
    const out = await engine.run(data.sql);
    postMessage({ id: data.id, ...out, image: engine.image === before ? null : engine.image });
  } catch (e) {
    postMessage({ id: data.id, results: [], error: `The engine did not load: ${e.message}`, ms: 0, image: null });
  }
};
