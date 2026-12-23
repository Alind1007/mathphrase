// Equations inside prose, and text that arrives in pieces.
import { CORE } from "./tables.js";
import { MathError, speak } from "./engine.js";

const ENVIRONMENTS = CORE.grammar.lines
  .filter((name) => !["split", "aligned", "gathered", "alignedat", "math"].includes(name))
  .join("|");
const OPENING = new RegExp(
  "(?<fence>^[ ]{0,3}(?:`{3,}|~{3,})[^\\n`]*\\n)" +
    "|(?<github>\\$`)|(?<code>`+)|(?<escape>\\\\[\\\\$`])|(?<display>\\$\\$)|(?<dollar>\\$)" +
    "|(?<bracket>\\\\\\[)|(?<paren>\\\\\\()" +
    `|(?<env>\\\\begin\\{(?:${ENVIRONMENTS})\\*?\\})|(?<comment><!--)`,
  "gm",
);
const ORDINALS = ["th", "st", "nd", "rd"];
const MAX_INLINE = 1000;
const MAX_DISPLAY = 8192;
const WORD = /[\p{L}\p{N}]/u;

const isMoney = (text) =>
  /^\$\d[\d,.]*(?:[kKmMbB]\b)?(?:\s+[A-Za-z]{2,}|\s*[-–]\s*\$|[ \t]*\n|\s*$)/.test(text);

function split(text, final) {
  const found = [];
  let position = 0;
  let plain = 0;
  const prose = (end) => {
    if (end > plain) found.push({ kind: "text", text: text.slice(plain, end), source: text.slice(plain, end), start: plain, display: false });
  };
  const wait = (at) => {
    prose(at);
    return found;
  };
  // Include the few spaces that may stand before a code fence.
  const fenceStart = (at) => {
    const line = text.lastIndexOf("\n", at - 1) + 1;
    const indented = at > 0 && line >= plain && /^ {1,3}$/.test(text.slice(line, at));
    return indented && (text[at] === "`" || text[at] === "~") ? line : at;
  };
  const WAIT = Symbol("wait");
  const closing = (pattern, start, limit, flags = "") => {
    const expression = new RegExp(pattern, `g${flags}`);
    expression.lastIndex = start;
    const match = expression.exec(text);
    if (!match && !final && text.length - start < limit) return WAIT;
    return match && match.index - start <= limit ? match : null;
  };
  for (;;) {
    OPENING.lastIndex = position;
    const match = OPENING.exec(text);
    if (!match) break;
    const at = match.index;
    const after = at + match[0].length;
    const kind = Object.keys(match.groups).find((name) => match.groups[name] !== undefined);
    if (!final && after === text.length) return wait(fenceStart(at));
    position = after;
    let segment = null;
    if (kind === "escape") continue;
    if ((kind === "code" || kind === "fence") && match[0].length > 200) continue;
    if (kind === "fence") {
      const mark = match[0].trim();
      const ticks = /^(?:`+|~+)/.exec(mark)[0];
      const end = closing(`^[ ]{0,3}${ticks}[\`~]*[ \\t]*$`, after, 1e7, "m");
      if (end === WAIT) return wait(at);
      const stop = end ? end.index + end[0].length : text.length;
      const body = (end && text.slice(after, end.index)) || text.slice(after, stop);
      const math = mark.slice(ticks.length).trim().toLowerCase() === "math";
      segment = { kind: math ? "math" : "code", text: body, start: after, source: text.slice(at, stop), display: math };
    } else if (kind === "code") {
      if (!final && match[0].length > 2 && !text.includes("\n", after)) {
        if (fenceStart(at) < at || at === 0 || text[at - 1] === "\n") return wait(fenceStart(at));
      }
      const end = closing(`(?<!\`)${match[0]}(?!\`)`, after, 1e4);
      if (end === WAIT) return wait(at);
      if (end && !final && end.index + end[0].length === text.length) return wait(at);
      if (end) segment = { kind: "code", text: text.slice(after, end.index), start: after, source: text.slice(at, end.index + end[0].length), display: false };
    } else if (kind === "comment") {
      const end = closing("-->", after, 1e5);
      if (end === WAIT) return wait(at);
      if (end) segment = { kind: "comment", text: "", start: after, source: text.slice(at, end.index + 3), display: false };
    } else if (kind === "env") {
      const name = match[0].slice("\\begin".length).replace(/[{}*]/g, "\\$&");
      const end = closing(`\\\\end${name}`, after, MAX_DISPLAY);
      if (end === WAIT) return wait(at);
      if (end) {
        const whole = text.slice(at, end.index + end[0].length);
        segment = { kind: "math", text: whole, start: at, source: whole, display: true };
      }
    } else if (kind === "dollar") {
      if (!final && text.length - after < 2) return wait(at);
      if (after >= text.length || /\s/.test(text[after])) continue;
      if (isMoney(text.slice(at)) && (final || !/^[\p{L}\p{N}]+$/u.test(text.slice(at).trimEnd()))) {
        if (final || /^\$[\d,.]+(?:\s+[A-Za-z]{2,}|[ \t]*\n)/.test(text.slice(at))) continue;
      }
      let end = closing("(?<!\\\\)\\$|\\n[ \\t]*\\n", after, MAX_INLINE);
      if (end === WAIT) return wait(at);
      if (end && end[0] !== "$") end = null;
      if (end) {
        const stop = end.index + 1;
        if (!final && stop === text.length) return wait(at);
        if (/\s/.test(text[end.index - 1]) || /\d/.test(text[stop] ?? "")) end = null;
      }
      if (end) segment = { kind: "math", text: text.slice(after, end.index), start: after, source: text.slice(at, end.index + 1), display: false };
    } else {
      const mark = { display: "(?<!\\\\)\\$\\$", bracket: "\\\\\\]", paren: "\\\\\\)", github: "`\\$" }[kind];
      const end = closing(mark, after, MAX_DISPLAY);
      if (end === WAIT) return wait(at);
      if (end) segment = { kind: "math", text: text.slice(after, end.index), start: after, source: text.slice(at, end.index + end[0].length), display: kind === "display" || kind === "bracket" };
    }
    if (segment && (segment.kind !== "math" || segment.text.trim())) {
      prose(at);
      found.push(segment);
      position = plain = at + segment.source.length;
    }
  }
  if (!final) {
    if (/(?:\\|\$|`|<|<!|<!-|~)$/.test(text)) {
      return wait(fenceStart(Math.max(plain, text.replace(/[\\$`<!~-]+$/, "").length)));
    }
    const cut = /(?<!\\)(?:\\\\)*(\\(?:b(?:e(?:g(?:i(?:n(?:\{[a-z*]*)?)?)?)?)?)?)$/.exec(text);
    const from = cut && text.length - cut[1].length;
    if (cut && from >= plain) return wait(from);
    const line = text.lastIndexOf("\n") + 1;
    if (line >= plain && /^[ ]{1,3}$/.test(text.slice(line))) return wait(line);
  }
  prose(text.length);
  return found;
}

/** Split a Markdown or LaTeX document into text, code and math segments. */
export const findMath = (text) => split(text, true);

/** Convert math in text that arrives in pieces, such as LLM output. */
export class MathStream {
  #buffer = "";
  #before = "";
  #afterMath = false;
  #lineStart = true;

  constructor(options = {}) {
    this.options = options;
  }

  feed(chunk) {
    this.#buffer += chunk;
    return this.#emit(false);
  }

  flush() {
    return this.#emit(true);
  }

  #read(segment) {
    try {
      return speak(segment.text, { strict: false, ...this.options });
    } catch (error) {
      if (!(error instanceof MathError)) throw error;
      return segment.source;
    }
  }

  #emit(final) {
    const prefix = this.#lineStart ? "" : "\0";
    let output = "";
    let used = 0;
    for (const segment of split(prefix + this.#buffer, final)) {
      if (!final && this.#afterMath && /^[tsnr]$/.test(segment.source)) break;
      used += segment.source.length;
      const math = segment.kind === "math";
      let text = math ? this.#read(segment) : segment.source.replace(/^\0/, "");
      const touching = WORD.test(this.#before.slice(-1)) && WORD.test(text.slice(0, 1));
      if (touching && math) text = ` ${text}`;
      else if (touching && this.#afterMath) {
        text = (ORDINALS.includes(text.slice(0, 2)) ? "-" : " ") + text;
      }
      output += text;
      this.#afterMath = math;
      this.#before = text || this.#before;
    }
    const consumed = this.#buffer.slice(0, Math.max(0, used - prefix.length));
    if (consumed) this.#lineStart = consumed.endsWith("\n");
    this.#buffer = this.#buffer.slice(consumed.length);
    return output;
  }
}

/** Replace every equation in a text with words. */
export function readText(text, options) {
  const stream = new MathStream(options);
  return stream.feed(text) + stream.flush();
}
