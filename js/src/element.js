// <math-phrase>: an equation you can see, hear and walk through with the arrow keys.
import { Explorer, MathError, parse, speak, toMathml } from "./engine.js";

const HINT = {
  en: "Press the down arrow to go inside, Enter to listen.",
  es: "Pulse flecha abajo para entrar, Intro para escuchar.",
  fr: "Flèche bas pour entrer, Entrée pour écouter.",
  de: "Pfeil nach unten zum Hineingehen, Eingabe zum Anhören.",
  hi: "अंदर जाने के लिए नीचे तीर, सुनने के लिए Enter दबाएँ।",
};
const VOICES = { en: "en-US", es: "es-ES", fr: "fr-FR", de: "de-DE", hi: "hi-IN" };
const MOVES = { ArrowDown: "into", ArrowUp: "out", ArrowRight: "next", ArrowLeft: "previous" };
const STYLE = `
  :host { display: inline-block; } :host([display]) { display: block; text-align: center; }
  .box { display: inline-block; padding: .15em .3em; border-radius: .3em; cursor: pointer; }
  .box:focus-visible { outline: 3px solid var(--math-phrase-focus, #2b50e0); outline-offset: 2px; }
  .on { background: var(--math-phrase-mark, #ffd84d); color: #14162b; border-radius: .2em; }
  .live { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .error { color: #b3261e; font-family: monospace; }`;

/** Speak with the browser's own voice; resolves when it finishes. */
export function say(text, { lang = "en", rate = 1, voice, onWord } = {}) {
  const engine = globalThis.speechSynthesis;
  if (!engine) return Promise.reject(new Error("This browser has no speech voice."));
  engine.cancel();
  return new Promise((resolve, reject) => {
    const speech = new SpeechSynthesisUtterance(text);
    speech.lang = VOICES[lang] ?? lang;
    speech.rate = rate;
    if (voice) speech.voice = voice;
    if (onWord) speech.onboundary = (event) => event.name !== "sentence" && onWord(event.charIndex);
    speech.onend = () => resolve();
    speech.onerror = (event) =>
      ["canceled", "interrupted"].includes(event.error) ? resolve() : reject(new Error(event.error));
    engine.speak(speech);
  });
}

/** MathML whose elements carry `data-part`, plus the matching tree nodes. */
export function linkedMathml(tree, options = {}) {
  const nodes = [];
  const markup = toMathml(tree, {
    ...options,
    mark: (node, text) => text.replace(/^<(\w+)/, `<$1 data-part="${nodes.push(node) - 1}"`),
  });
  return { markup, nodes };
}

const Base = globalThis.HTMLElement ?? class {};

export class MathPhraseElement extends Base {
  static observedAttributes = ["latex", "lang", "display"];

  connectedCallback() {
    this.latex ??= this.getAttribute("latex") ?? this.textContent.trim();
    this.render();
  }

  attributeChangedCallback(name, before, after) {
    if (!this.isConnected || before === after) return;
    if (name === "latex") this.latex = after ?? "";
    this.render();
  }

  get language() {
    const code = (this.getAttribute("lang") ?? this.closest("[lang]")?.lang ?? "en").slice(0, 2);
    return code in HINT ? code : "en";
  }

  render() {
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    const lang = this.language;
    root.innerHTML = `<style>${STYLE}</style><span class="box" tabindex="0"></span><span class="live" aria-live="assertive"></span>`;
    const box = root.querySelector(".box");
    try {
      const tree = parse(this.latex);
      const { markup, nodes } = linkedMathml(tree, { display: this.hasAttribute("display"), lang });
      box.innerHTML = markup;
      box.firstChild.setAttribute("aria-hidden", "true");
      box.setAttribute("role", "application");
      box.setAttribute("aria-label", `${speak(this.latex, { lang })}. ${HINT[lang]}`);
      this.walk = new Explorer(tree, { lang });
      this.nodes = nodes;
      box.onkeydown = (event) => this.key(event);
      box.onclick = () => this.listen();
    } catch (error) {
      if (!(error instanceof MathError)) throw error;
      box.className = "error";
      box.textContent = this.latex;
      box.title = error.message;
    }
  }

  key(event) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const move = MOVES[event.key];
    if (move) {
      event.preventDefault();
      this.announce(this.walk[move]() ?? this.walk.here());
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      this.listen();
    }
  }

  announce(text) {
    const root = this.shadowRoot;
    root.querySelector(".live").textContent = text;
    root.querySelector(".on")?.classList.remove("on");
    const part = this.nodes.indexOf(this.walk.node);
    if (this.walk.depth) root.querySelector(`[data-part="${part}"]`)?.classList.add("on");
    this.dispatchEvent(new CustomEvent("explore", { detail: { text, depth: this.walk.depth } }));
  }

  /** Speak the part under the cursor. */
  listen() {
    return say(this.walk.here(), { lang: this.language }).catch(() => {});
  }
}

export function define(name = "math-phrase") {
  if (globalThis.customElements && !customElements.get(name)) {
    customElements.define(name, MathPhraseElement);
  }
}

/** The LaTeX behind an equation drawn by KaTeX, MathJax, or native MathML. */
export function latexOf(element) {
  const note = element.querySelector('annotation[encoding="application/x-tex"]');
  if (note) return note.textContent;
  if (element.dataset?.latex) return element.dataset.latex;
  const list = globalThis.MathJax?.startup?.document?.math;
  for (const item of list ?? []) if (item.typesetRoot === element) return item.math;
  return null;
}

/**
 * Let readers click any equation on a page to hear it. Existing accessibility markup is
 * left as it is, so screen readers keep using their own math support.
 */
export function enhance(root = document, { lang = "en", selector = ".katex, mjx-container, math, [data-latex]" } = {}) {
  let count = 0;
  for (const element of root.querySelectorAll(selector)) {
    if (element.dataset.mathphrase || element.parentElement?.closest(selector)) continue;
    const latex = latexOf(element);
    if (!latex) continue;
    let words;
    try {
      words = speak(latex, { lang, strict: false });
    } catch {
      continue;
    }
    element.dataset.mathphrase = words;
    element.title ||= words;
    element.style.cursor = "pointer";
    element.addEventListener("click", () => say(words, { lang }).catch(() => {}));
    count++;
  }
  return count;
}
