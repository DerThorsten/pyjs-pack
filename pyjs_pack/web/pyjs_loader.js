// Starts pyjs and the app. config.json, written by pyjs-pack, says what to
// load and which file to start.
//
//   import { start } from "./pyjs_loader.js";
//   const pyjs = await start();      // resolves when the app runs
//
// The page needs a <canvas id="canvas">; its parent element is the stage, the
// room the canvas has. What happens is told with events on window:
//
//   pyjs-pack:progress   detail: {item, phase, done, total, fraction (0..1), text}
//   pyjs-pack:ready      detail: {pyjs}: the app runs
//   pyjs-pack:error      detail: {text}: loading failed, or a python error
//
// globalThis.pyjsPack = {canvas, stage, error(text), fullscreen: {toggle(), active()}}
// is there for python (pyjs.js.globalThis.pyjsPack) and other scripts.

const emit = (name, detail = {}) => window.dispatchEvent(new CustomEvent(`pyjs-pack:${name}`, { detail }));

/** fullscreen: the stage (so the canvas is sized there as in the page) */
export const fullscreen = {
  active: () => (document.fullscreenElement ?? document.webkitFullscreenElement) === pyjsPack.stage,
  toggle: () => {
    const stage = pyjsPack.stage;
    if (fullscreen.active()) (document.exitFullscreen ?? document.webkitExitFullscreen).call(document);
    else {
      // (browsers want a click or key press shortly before)
      const request = stage.requestFullscreen ?? stage.webkitRequestFullscreen;
      Promise.resolve(request?.call(stage)).catch((e) => console.info("fullscreen not granted:", e?.message ?? e));
    }
    pyjsPack.canvas.focus({ preventScroll: true });
  },
};

const pyjsPack = (globalThis.pyjsPack = {
  canvas: null,
  stage: null,
  fullscreen,
  error: (text) => emit("error", { text }),
});

// Python, before the app: the app directory is unpacked at /app (the working
// directory, on sys.path), the canvas is pyjs' (SDL / GLFW draw on it), the
// pre-main file is the module `pyjs_pack_pre_main`.
//
// The main file returns once the app runs (nothing blocks in the browser).
// A main file with a top level `async def main()` is run as "__async_main__"
// (its `if __name__ == "__main__": asyncio.run(main())` of the desktop is
// skipped) and main() is scheduled on pyjs' event loop, which always runs.
const SETUP = `
import ast, asyncio, os, runpy, sys, traceback, types
import pyjs

sys.path.insert(0, "/app")
os.chdir("/app")
pyjs.set_canvas(pyjs.js.globalThis.pyjsPack.canvas)


def _load_pre_main(source):
    module = types.ModuleType("pyjs_pack_pre_main")
    sys.modules[module.__name__] = module
    exec(compile(source, "<pre-main>", "exec"), module.__dict__)
    return module


def _report(task):
    if not task.cancelled() and task.exception():
        text = "".join(traceback.format_exception(task.exception()))
        print(text, file=sys.stderr)
        pyjs.js.globalThis.pyjsPack.error(text)


def _run(pre_main, entry, width, height):
    if hasattr(pre_main, "before_main"):
        pre_main.before_main(width, height)
    sys.argv = [entry]
    with open(entry, encoding="utf-8") as f:
        body = ast.parse(f.read()).body
    if any(isinstance(n, ast.AsyncFunctionDef) and n.name == "main" for n in body):
        main = runpy.run_path(entry, run_name="__async_main__")["main"]
        asyncio.ensure_future(main()).add_done_callback(_report)
    else:
        runpy.run_path(entry, run_name="__main__")


def _resize(pre_main, width, height):
    if hasattr(pre_main, "on_resize"):
        pre_main.on_resize(width, height)
`;

/** pyjs' progress -> pyjs-pack:progress events. fraction: the bytes downloaded
 * of `size` (about what a first visit downloads); it never goes back */
function progressReporter(size) {
  const downloaded = new Map(); // item: bytes
  let fraction = 0;
  return ({ item, phase, done, total }) => {
    if (phase === "download") downloaded.set(item, done);
    let bytes = 0;
    for (const n of downloaded.values()) bytes += n;
    // (python starting: all is there, also on a visit with everything cached)
    const now = phase === "start" || phase === "link" ? 0.95 : Math.min(0.9, size ? bytes / size : 0);
    fraction = Math.max(fraction, now);
    emit("progress", { item, phase, done, total, fraction, text: `${phase} ${String(item).split("/").pop()}…` });
  };
}

/** the canvas in the stage. resize: `resize(width, height)` whenever the stage
 * changes (the app follows it); fit: the canvas scaled to the stage, its aspect
 * kept (the app sets its resolution; SDL / GLFW map the mouse by the css size);
 * fixed: left alone */
function setupCanvas(mode, resize) {
  const { canvas, stage } = pyjsPack;
  document.body.classList.add(`canvas-${mode}`);
  if (mode === "fixed") return;
  const layout = () => {
    const width = stage.clientWidth;
    const height = stage.clientHeight;
    if (width <= 0 || height <= 0) return;
    if (mode === "resize") return resize(width, height);
    if (!canvas.width || !canvas.height) return;
    const scale = Math.min(width / canvas.width, height / canvas.height);
    canvas.style.width = `${Math.floor(canvas.width * scale)}px`;
    canvas.style.height = `${Math.floor(canvas.height * scale)}px`;
  };
  new ResizeObserver(layout).observe(stage);
  if (mode === "fit") {
    new MutationObserver(layout).observe(canvas, { attributes: true, attributeFilter: ["width", "height"] });
  }
}

async function run({ config: configUrl, canvas }) {
  pyjsPack.canvas = canvas;
  pyjsPack.stage = canvas.parentElement;
  const base = new URL(configUrl, location.href);
  const absolute = (url) => new URL(url, base).href;
  const config = await (await fetch(base, { cache: "no-cache" })).json();
  const size = () => `${Math.max(1, pyjsPack.stage.clientWidth)}, ${Math.max(1, pyjsPack.stage.clientHeight)}`;

  for (const url of config.js) await import(absolute(url));
  const { initializePyjsRuntime } = await import(absolute(config.pyjs));
  const pyjs = await initializePyjsRuntime({
    urls: config.urls.map(absolute),
    archives: config.archives.map(({ url, path }) => ({ url: absolute(url), path, cache: true })),
    env: config.env,
    onProgress: progressReporter(config.size),
  });
  globalThis.pyjs = pyjs; // for the browser console

  await pyjs.runPythonAsync(SETUP);
  await pyjs.runPythonAsync(`_pre_main = _load_pre_main(${JSON.stringify(config.pre_main)})`);
  await pyjs.runPythonAsync(`_run(_pre_main, ${JSON.stringify(config.main)}, ${size()})`);

  console.info("pyjs-pack running:", config.main);
  emit("ready", { pyjs });
  canvas.focus({ preventScroll: true }); // keys go to the app
  setupCanvas(config.canvas, () => pyjs.runPython(`_resize(_pre_main, ${size()})`));
  pyjs.saveBytecode(); // faster start on the next visit
  return pyjs;
}

/** Start the app: resolves with the pyjs runtime once the app runs.
 * options: `config` (url of config.json), `canvas` (the element). */
export async function start({ config = "config.json", canvas = document.getElementById("canvas") } = {}) {
  try {
    return await run({ config, canvas });
  } catch (error) {
    emit("error", { text: `error: ${error?.message ?? error}` });
    throw error;
  }
}
