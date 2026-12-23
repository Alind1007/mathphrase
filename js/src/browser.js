// The one-line script tag: defines <math-phrase> and offers window.Mathphrase.
import * as api from "./index.js";

api.define();
globalThis.Mathphrase = api;
const script = globalThis.document?.currentScript;
if (script?.hasAttribute("data-enhance")) {
  const run = () => api.enhance(document, { lang: script.dataset.lang ?? "en" });
  if (document.readyState === "complete") run();
  else addEventListener("load", run);
}
