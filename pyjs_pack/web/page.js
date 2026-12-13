// The default page: the loading screen and errors, from the loader's events.

import { fullscreen, start } from "./pyjs_loader.js";

const $ = (id) => document.getElementById(id);

window.addEventListener("pyjs-pack:progress", (e) => {
  $("loading-bar").style.width = `${Math.round(100 * e.detail.fraction)}%`;
  $("loading-step").textContent = e.detail.text;
});
window.addEventListener("pyjs-pack:ready", () => { $("loading").hidden = true; });
window.addEventListener("pyjs-pack:error", (e) => {
  $("status").textContent = e.detail.text;
  $("loading").hidden = true;
});
$("fullscreen")?.addEventListener("click", fullscreen.toggle);

start().catch((error) => console.error(error));
