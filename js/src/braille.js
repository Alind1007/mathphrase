// Nemeth Braille for common mathematics; see mathphrase/braille.py for the rules.
import { MathError, internals, parse } from "./engine.js";

const { SYMBOLS, GREEK, LIMITS, symbolClass, splitScripts, chunk } = internals;
const SPACE = "⠀";
const NUMBER = "⠼";
const zip = (keys, values) => Object.fromEntries([...keys].map((key, i) => [key, [...values][i]]));
const LETTERS = zip("abcdefghijklmnopqrstuvwxyz", "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵");
const DIGITS = zip("0123456789.,", "⠴⠂⠆⠒⠲⠢⠖⠶⠦⠔⠨⠠");
const GREEK_CELLS = {
  alpha: "⠁", beta: "⠃", gamma: "⠛", delta: "⠙", epsilon: "⠑", zeta: "⠵", eta: "⠱", theta: "⠹",
  iota: "⠊", kappa: "⠅", lambda: "⠇", mu: "⠍", nu: "⠝", xi: "⠭", omicron: "⠕", pi: "⠏", rho: "⠗",
  sigma: "⠎", tau: "⠞", upsilon: "⠥", phi: "⠋", chi: "⠯", psi: "⠽", omega: "⠺",
};
const FENCES = {
  "(": "⠷", ")": "⠾", "[": "⠈⠷", "]": "⠈⠾", "{": "⠨⠷", "}": "⠨⠾", "<": "⠨⠨⠷", ">": "⠨⠨⠾",
  "|": "⠳", "||": "⠳⠳", ".": "",
};
const SIDES = { floor: ["⠈⠰⠷", "⠈⠰⠾"], ceil: ["⠈⠘⠷", "⠈⠘⠾"] };
const FONTS = {
  bold: "⠸", "blackboard bold": "⠈", calligraphic: "⠈", fraktur: "⠸", "sans serif": "⠠⠨",
  roman: "", italic: "", monospace: "",
};
const ACCENTS = { vector: "⠫⠕", hat: "⠸⠣", dot: "⠡", "double dot": "⠡⠡", tilde: "⠈⠱" };
const INTEGRALS = { "\\int": "⠮", "\\iint": "⠮⠮", "\\iiint": "⠮⠮⠮", "\\oint": "⠮⠈⠫⠉⠻" };
const BIG = { "\\sum": "⠨⠠⠎", "\\prod": "⠨⠠⠏", "\\bigcup": "⠨⠬", "\\bigcap": "⠨⠩" };
const MATRIX = { pmatrix: ["⠠⠷", "⠠⠾"], bmatrix: ["⠠⠈⠷", "⠠⠈⠾"], vmatrix: ["⠠⠳", "⠠⠳"] };
const trim = (cells) => cells.replace(/^⠀+|⠀+$/g, "");
const isAscii = (text) => /^[ -~]+$/.test(text);
const digits = (value) => [...value].map((c) => DIGITS[c]).join("");
const letter = (c) => (c !== c.toLowerCase() ? "⠠" : "") + LETTERS[c.toLowerCase()];
const word = (text) => [...text].map((c) => (c === " " ? SPACE : letter(c))).join("");

function unsupported(item, what) {
  return new MathError(`${what} is not supported in Braille yet`, item.start);
}

function greek(value) {
  const [, name, variant] = GREEK.get(value);
  if (variant === "variant" && name !== "epsilon") return `⠨⠈${GREEK_CELLS[name]}`;
  return `⠨${variant === "capital" ? "⠠" : ""}${GREEK_CELLS[name]}`;
}

class Nemeth {
  out = "";
  level = "";
  written = "";
  enclosed = 0;
  fresh = false;
  roots = 0;
  isolatedStart = false;
  whole = false;

  put(cells) {
    if (!cells) return;
    for (const cell of cells) {
      if (cell === SPACE) {
        if (this.out && !this.out.endsWith(SPACE)) this.out += SPACE;
        this.written = "";
        continue;
      }
      if (this.written !== this.level) {
        this.out += this.level || "⠐";
        this.written = this.level;
      }
      this.out += cell;
    }
  }

  node(item, before = null, after = null) {
    if (!this[item.kind]) throw unsupported(item, `${item.kind} structure`);
    this[item.kind](item, before, after);
  }

  isolated(item) {
    const inner = new Nemeth();
    inner.isolatedStart = true;
    inner.node(item);
    return trim(inner.out) + (inner.written ? "⠐" : "");
  }

  num({ value }) {
    const { out } = this;
    let start = (!out && !this.level) || (out.endsWith(SPACE) && !(this.enclosed && out.endsWith("⠠⠀")));
    if (out.endsWith("⠤") && (out.length === 1 || out.at(-2) === SPACE)) start = true;
    const skip = this.isolatedStart && !out;
    this.put((this.fresh || (start && !skip) ? NUMBER : "") + digits(value));
    this.fresh = false;
  }

  id({ value }) { this.put(letter(value)); }
  blank() { this.put(SPACE); }

  text(item, before) {
    const bad = /[^a-zA-Z ]/u.exec(item.value);
    if (bad) {
      const char = String.fromCodePoint(item.value.codePointAt(bad.index));
      throw unsupported(item, `text character ${char === "'" ? `"'"` : `'${char}'`}`);
    }
    this.put((before ? SPACE : "") + word(item.value) + SPACE);
  }

  sym(item, before) {
    const { value } = item;
    if (GREEK.has(value)) return this.put(greek(value));
    if (value === "|" || value === "||") return this.put(FENCES[value]);
    if (value === ",") {
      this.out += "⠠⠀";
      this.written = this.level;
      return undefined;
    }
    let cells = SYMBOLS.get(value)[2];
    if (!cells) throw unsupported(item, value);
    if (["\\ldots", "\\cdots"].includes(value) && ["bin", "edge"].includes(symbolClass(before))) {
      cells = cells.replace(/^⠀+/, "");
    }
    return this.put(cells);
  }

  fn({ value }, before, after) {
    this.put(word(value.slice(1)));
    if (after) this.put(SPACE);
  }

  op(item) {
    if (!/^[a-zA-Z ]+$/.test(item.value)) throw unsupported(item, "operator name");
    this.put(word(item.value));
  }

  bigCells(item) {
    const cells = INTEGRALS[item.value] ?? BIG[item.value];
    if (cells) return cells;
    if (isAscii(LIMITS.get(item.value))) return word(LIMITS.get(item.value));
    throw unsupported(item, item.value);
  }

  big(item, before, after) {
    this.put(this.bigCells(item));
    if (isAscii(LIMITS.get(item.value)) && after) this.put(SPACE);
  }

  seq({ kids }, before, after) {
    kids.forEach((kid, i) => this.node(kid, kids[i - 1] ?? before, kids[i + 1] ?? after));
  }

  group({ kids }, before, after) { this.node(kids[0], before, after); }

  frac(item, before) {
    const prefix = "⠠".repeat(fractionDepth(item) - 1);
    const mixed = before?.kind === "num" && item.kids.every((kid) => kid.kind === "num") ? "⠸" : "";
    this.put(`${mixed}${prefix}⠹`);
    this.node(item.kids[0]);
    this.put(`${prefix}⠌`);
    this.node(item.kids[1]);
    this.put(mixed + prefix + NUMBER);
  }

  binom({ kids }) {
    this.put("⠷");
    this.fresh = kids[0].kind === "num";
    this.node(kids[0]);
    this.put("⠩");
    this.fresh = kids[1].kind === "num";
    this.node(kids[1]);
    this.put("⠾");
  }

  root({ kids }) {
    const depth = this.roots;
    const prefix = "⠨".repeat(depth);
    if (kids[1]) {
      this.put(`${prefix}⠣`);
      this.node(kids[1]);
    }
    this.put(`${prefix}⠜`);
    this.roots = depth + 1;
    this.node(kids[0]);
    this.roots = depth;
    this.put(`${prefix}⠻`);
  }

  fence({ value, kids }) {
    const [opening, closing] = value.split(" ");
    this.put(SIDES[opening]?.[0] ?? FENCES[opening]);
    this.enclosed++;
    this.node(kids[0]);
    this.enclosed--;
    this.put(SIDES[closing]?.[1] ?? FENCES[closing]);
  }

  font(item, before, after) {
    const [body] = item.kids;
    const mark = FONTS[item.value];
    if (!mark) this.node(body, before, after);
    else if (body.kind === "id") this.put(`${mark}⠰${letter(body.value)}`);
    else if (body.kind === "num") this.put(mark + NUMBER + digits(body.value));
    else if (body.kind === "sym" && GREEK.has(body.value)) this.put(mark + greek(body.value));
    else throw unsupported(item, `${item.value} on a longer expression`);
  }

  modified(base, cells, below = false) {
    this.put("⠐");
    this.fresh = base.kind === "num";
    this.node(base);
    this.put(`${below ? "⠩" : "⠣"}${cells}⠻`);
  }

  accent(item, before) {
    const { value } = item;
    let [body] = item.kids;
    while (body.kind === "group") [body] = body.kids;
    const inner = body.kind === "font" ? body.kids[0] : body;
    if (["bar", "overline", "underline"].includes(value)) {
      const below = value === "underline";
      if (inner.kind === "id" || GREEK.has(inner.value)) {
        this.node(body, before);
        this.put(below ? "⠩⠱" : "⠱");
      } else {
        this.modified(body, "⠤⠤⠤⠤", below);
      }
      return;
    }
    if (!ACCENTS[value]) throw unsupported(item, `${value} accent`);
    this.modified(body, ACCENTS[value]);
  }

  over(item) { this.labelled(item, "⠣"); }
  under(item) { this.labelled(item, "⠩"); }

  labelled({ kids: [base, label] }, mark) {
    const relation = symbolClass(base) === "rel" ? SPACE : "";
    this.put(relation);
    this.put(`⠐${base.kind === "num" ? NUMBER : ""}${this.isolated(base)}`);
    this.put(`${mark}${this.isolated(label)}⠻`);
    this.put(relation);
  }

  script(item, before, after) {
    const [base] = item.kids;
    const { _: low, "^": high } = splitScripts(item);
    const marks = item.value.split(" ");
    const count = (mark) => marks.filter((op) => op[0] === mark).map((op) => Number(op.slice(1)));
    if (base.kind === "big" && !INTEGRALS[base.value]) {
      this.put(`⠐${this.bigCells(base)}`);
      if (low) this.put(`⠩${this.isolated(low)}`);
      if (high) this.put(`⠣${this.isolated(high)}`);
      this.put("⠻");
      if (isAscii(LIMITS.get(base.value)) && after) this.put(SPACE);
      return;
    }
    if (base.kind === "fn") this.put(word(base.value.slice(1)));
    else if (base.kind === "op") this.op(base);
    else this.node(base, before);
    for (const times of count("'")) this.put("⠄".repeat(times));
    const outer = this.level;
    if (low) {
      const numeric = low.kind === "num" && ["id", "fn", "sym", "accent"].includes(base.kind);
      if (numeric && !low.value.includes(".")) {
        this.put(digits(low.value));
      } else {
        this.level = `${outer}⠰`;
        this.node(low);
      }
    }
    if (high) {
      this.level = `${outer}⠘`;
      this.node(high);
    }
    this.level = outer;
    for (const times of count("!")) this.put("⠯".repeat(times));
    if (base.kind === "fn" && after) this.put(SPACE);
  }

  matrix(item) {
    if (!MATRIX[item.value]) throw unsupported(item, `${item.value} environment`);
    const [left, right] = MATRIX[item.value];
    chunk(item.kids, item.cols).forEach((row, index) => {
      if (index) this.put(SPACE);
      this.put(left);
      row.forEach((cell, column) => {
        if (column) this.put(SPACE);
        const inner = new Nemeth();
        inner.node(cell);
        this.put(trim(inner.out));
      });
      this.put(right);
    });
  }

  lines(item) {
    const { kids } = item;
    if (!this.whole) throw unsupported(item, "a stack of lines inside an equation");
    this.out += kids.map((line) => {
      const inner = new Nemeth();
      inner.node(line);
      return trim(inner.out);
    }).join("\n");
  }
}

function fractionDepth(item) {
  const deepest = ({ kind, kids }) => {
    const inside = Math.max(0, ...(kind === "script" ? kids.slice(0, 1) : kids).map(deepest));
    return kind === "frac" ? inside + 1 : inside;
  };
  return deepest(item);
}

/** Return Nemeth Braille cells for common math (experimental). */
export function toBraille(expression, options) {
  const writer = new Nemeth();
  const tree = parse(expression, options);
  writer.whole = tree.kind === "lines";
  writer.node(tree);
  return trim(writer.out);
}
