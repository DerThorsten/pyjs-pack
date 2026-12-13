// The page's side of pre-main = "praylib".

// what praylib looks for in the page: toggle_fullscreen(), errors in a frame
globalThis.praylibFullscreen = globalThis.pyjsPack.fullscreen;
globalThis.praylibError = globalThis.pyjsPack.error;

// disable_cursor(): raylib asks for the pointer lock on every input event until
// it has it. Only an event on the canvas itself may grant it: a click on a
// button of the page must not lock the mouse
let inputTarget = null;
for (const type of ["mousedown", "pointerdown", "touchstart", "keydown"]) {
  window.addEventListener(type, (e) => { inputTarget = e.target; }, true);
}
const requestPointerLock = HTMLCanvasElement.prototype.requestPointerLock;
HTMLCanvasElement.prototype.requestPointerLock = function (...args) {
  if (inputTarget !== this) return Promise.resolve();
  return requestPointerLock.apply(this, args);
};

// browsers grant the pointer lock only after a user gesture (raylib asks again
// on the next input event) and reject the request otherwise: not an error
window.addEventListener("unhandledrejection", (e) => {
  if (/pointer ?lock/i.test(String(e.reason?.message ?? e.reason))) {
    e.preventDefault();
    console.info("pointer lock not granted (needs a click):", e.reason?.message ?? e.reason);
  }
});
