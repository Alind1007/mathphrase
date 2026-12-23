// Mathphrase for JavaScript. A line-by-line sibling of the Python engine: both read the
// same JSON tables, and `npm test` compares them on thousands of equations.
import { CORE, LANGUAGE_TABLES } from "./tables.js";

export const version = "1.0.0";
export const LANGUAGES = ["en", "es", "fr", "de", "hi"];
export const STYLES = ["natural", "structured"];
export const MAX_LENGTH = 8192;
export const MAX_DEPTH = 48;
const MAX_TOKENS = 20000;

const table = (object) => new Map(Object.entries(object));
const SYMBOLS = table(CORE.symbols);
const FUNCTIONS = table(CORE.functions);
const LIMITS = table(CORE.limits);
const GREEK = table(CORE.greek);
const ALIASES = table(CORE.aliases);
const { grammar: G } = CORE;
const [FENCES, FENCE_ALIASES, FONTS, ACCENTS, MATRICES, NEGATED, XARROWS, INFIX, SWITCHES] = [
  G.fences, G.fenceAliases, G.fonts, G.accents, G.matrices, G.negated, G.xarrows, G.infix, G.switches,
].map(table);
const [SPACING, IGNORED, TEXT, TRANSPARENT, CASES, LINES] = [
  G.spacing, G.ignored, G.text, G.transparent, G.cases, G.lines,
].map((list) => new Set(list));
const OPENERS = new Map([...[...FENCES].map(([k, v]) => [k, v[1]]), ["|", "|"], ["\\|", "||"], [".", "."]]);
const CLOSERS = new Map([...[...FENCES].map(([, v]) => [v[0], v[1]]), ["|", "|"], ["\\|", "||"], [".", "."]]);

export function language(code) {
  const base = String(code).replaceAll("_", "-").split("-")[0].toLowerCase();
  if (!LANGUAGES.includes(base)) {
    throw new RangeError(`unsupported language '${code}'; choose from ${LANGUAGES.join(", ")}`);
  }
  return LANGUAGE_TABLES[base];
}

export class MathError extends Error {
  constructor(message, position = 0, expression = "", hint = "") {
    const before = expression.slice(0, position);
    const line = before.split("\n").length;
    const column = position - before.lastIndexOf("\n");
    super(`${message} (line ${line}, column ${column})${hint ? `; ${hint}` : ""}`);
    Object.assign(this, { name: "MathError", detail: message, position, line, column, hint });
  }
}

// -- tree ---------------------------------------------------------------------
const node = (kind, value = "", kids = [], start = 0, end = 0, cols = 0) => ({
  kind, value, kids, start, end, cols,
});
const symbol = (name) => SYMBOLS.get(name) ?? ["", "", ""];

// -- lexer --------------------------------------------------------------------
const TOKEN =
  /\\\\(?:\s*\[-?[0-9.]+\s*[a-z]{2}\])?|\\[a-zA-Z]+|\\[^\n\r]|\\\n|[0-9]+(?:(?:\{,\}[0-9]{3})+)?(?:\.[0-9]+)?|\.[0-9]+|\S/gu;
const POSTFIX = ["^", "_", "!", "'"];
const BAR_ENDS = [")", "]", "}", "\\}", "\\right", "\\end", "&", "\\\\", "^", "_"];
const WRAPPERS = [["$$", "$$"], ["$", "$"], ["\\(", "\\)"], ["\\[", "\\]"]];
const isDigit = (c) => c >= "0" && c <= "9";
const words = (text) => text.split(/\s+/).filter(Boolean).join(" ");
// Matches Python's str.isprintable for everything that can occur in a label.
const UNPRINTABLE = /[\p{C}\p{Zl}\p{Zp}]|(?! )\p{Zs}/u;

class Lexer {
  constructor(expression, macros) {
    this.expression = expression;
    this.macros = new Map(
      Object.entries(macros ?? {}).map(([name, body]) => [
        `\\${name.replace(/^\\+/, "")}`,
        Array.isArray(body) ? body : [countArguments(body), body],
      ]),
    );
  }

  error(message, position, hint = "") {
    return new MathError(message, position, this.expression, hint);
  }

  braced(source, position, limit, what) {
    while (position < limit && /\s/.test(source[position])) position++;
    if (position >= limit || source[position] !== "{") {
      throw this.error(`expected braced ${what}`, position);
    }
    let depth = 0;
    for (let index = position; index < limit; index++) {
      if ("{}".includes(source[index]) && source[index - 1] !== "\\") {
        depth += source[index] === "{" ? 1 : -1;
        if (depth === 0) return [position + 1, index];
      }
    }
    throw this.error(`unclosed ${what}`, limit);
  }

  text(raw, start, name) {
    const result = [];
    const parts = raw.split("$");
    if (parts.length % 2 === 0) throw this.error("unmatched $ in text label", start);
    parts.forEach((part, index) => {
      if (index % 2) {
        result.push(...this.scan(this.expression, start, start + part.length, 1));
      } else {
        let clean = part.replace(/\\([ _%&#$])/g, "$1").replaceAll("~", " ");
        for (let offset = 0; offset < clean.length; offset++) {
          const char = String.fromCodePoint(clean.codePointAt(offset));
          if ("{}\\".includes(char) || (!" \t\n\r".includes(char) && UNPRINTABLE.test(char))) {
            throw this.error(
              "text labels cannot contain TeX commands, braces or control characters",
              Math.min(start + offset, this.expression.length),
            );
          }
          if (char.length > 1) offset++;
        }
        clean = words(clean);
        if (clean) result.push({ value: name, position: start, end: start + part.length, raw: clean });
      }
      start += part.length + 1;
    });
    if (!result.length) throw this.error("empty text label", start - 1);
    return result;
  }

  scan(source, start, end, depth = 0) {
    const result = [];
    let position = start;
    const find = new RegExp(TOKEN.source, TOKEN.flags);
    const window = source.slice(0, end);
    for (;;) {
      find.lastIndex = position;
      const match = find.exec(window);
      if (!match) break;
      let value = match[0];
      const at = match.index;
      position = at + value.length;
      if (value[0] === "." && ["\\left", "\\right"].includes(result.at(-1)?.value)) {
        value = ".";
        position = at + 1;
      }
      if (value.startsWith("\\\\") || value === "\\cr") value = "\\\\";
      if (SPACING.has(value)) continue;
      if (value === "%" && depth === 0) {
        throw this.error("a bare % starts a TeX comment", at, "write \\% for percent");
      }
      value = FENCE_ALIASES.get(value) ?? value;
      if (TEXT.has(value) || ["\\begin", "\\end", "\\operatorname", "\\tag"].includes(value)) {
        if (window[position] === "*") position++;
        const isName = value === "\\begin" || value === "\\end";
        const what = isName ? "environment name" : "text label";
        const [left, right] = this.braced(source, position, end, what);
        const raw = source.slice(left, right);
        position = right + 1;
        if (isName) {
          if (!/^[a-zA-Z]+\*?$/.test(raw)) throw this.error("expected environment name", left);
          const name = raw.replace(/\*+$/, "");
          result.push({ value, position: at, end: right + 1, raw: name });
          if (value === "\\begin" && ["array", "alignat", "alignedat"].includes(name)) {
            position = this.braced(source, position, end, "column specification")[1] + 1;
          }
        } else if (value === "\\operatorname") {
          let label = words(raw.replace(/\\[,;:! ]|~/g, " "));
          label = label.replace(/\\math(?:rm|bf|sf|it)|[{}]/g, "").trim();
          if (!/^[\p{L}\p{M}]+(?:[ -][\p{L}\p{M}]+)*$/u.test(label)) {
            throw this.error("operator names must contain only letters and spaces", left);
          }
          const known = { argmax: "\\argmax", argmin: "\\argmin" }[label.replaceAll(" ", "")];
          result.push({ value: known ?? value, position: at, end: right + 1, raw: label });
        } else if (value === "\\tag") {
          result.push({ value, position: at, end: right + 1, raw });
        } else {
          result.push(...this.text(raw, left, "\\text"));
        }
        continue;
      }
      if (IGNORED.has(value)) {
        if (window[position] === "*") position++;
        position = this.braced(source, position, end, "argument")[1] + 1;
        continue;
      }
      if (value === "\\textcolor") {
        position = this.braced(source, position, end, "color")[1] + 1;
        continue;
      }
      result.push({ value, position: at, end: position, raw: "" });
      if (result.length > MAX_TOKENS) throw this.error("expression is too complex", at);
    }
    return result;
  }

  expand(tokens) {
    if (!this.macros.size) return tokens;
    let budget = MAX_TOKENS;
    const stack = tokens.map((token) => [token, 0]).reverse();
    const result = [];
    while (stack.length) {
      const [token, depth] = stack.pop();
      const macro = this.macros.get(token.value);
      if (!macro) {
        result.push(token);
        continue;
      }
      if (depth > 32) throw this.error("macro expands without end", token.position);
      const [count, body] = macro;
      const given = [];
      for (let i = 0; i < count; i++) given.push(this.macroArgument(stack, token));
      for (const piece of this.macroBody(body, token).reverse()) {
        if (/^#[1-9]$/.test(piece.value)) {
          const index = Number(piece.value[1]) - 1;
          if (index >= count) throw this.error("macro uses a missing argument", token.position);
          for (const item of [...given[index]].reverse()) stack.push([item, depth]);
          budget -= given[index].length;
        } else {
          stack.push([piece, depth + 1]);
        }
        budget--;
      }
      if (budget < 0) throw this.error("macro expansion is too large", token.position);
    }
    return result;
  }

  macroArgument(stack, call) {
    if (!stack.length) throw this.error("macro is missing an argument", call.position);
    const first = stack.pop()[0];
    if (first.value !== "{") return [first];
    const inner = [first];
    let depth = 1;
    while (depth) {
      if (!stack.length) throw this.error("macro argument is not closed", call.position);
      const token = stack.pop()[0];
      depth += (token.value === "{") - (token.value === "}");
      inner.push(token);
    }
    return inner.length !== 2 ? inner.slice(1, -1) : inner;
  }

  macroBody(body, call) {
    let pieces;
    try {
      pieces = new Lexer(body).scan(body, 0, body.length, 1);
    } catch (error) {
      if (!(error instanceof MathError)) throw error;
      throw this.error(`macro ${call.value}: ${error.detail}`, call.position);
    }
    const merged = [];
    const spot = { position: call.position, end: call.end };
    for (const piece of pieces) {
      if (merged.at(-1)?.value === "#" && /^\d+$/.test(piece.value)) {
        merged[merged.length - 1] = { ...spot, value: `#${piece.value[0]}`, raw: "" };
        if (piece.value.length > 1) merged.push({ ...spot, value: piece.value.slice(1), raw: "" });
      } else {
        merged.push({ ...spot, value: piece.value, raw: piece.raw });
      }
    }
    return merged;
  }
}

const countArguments = (body) =>
  Math.max(0, ...[...body.matchAll(/#([1-9])/g)].map((match) => Number(match[1])));

// -- parser -------------------------------------------------------------------
class Parser {
  constructor(expression, tokens, end, strict) {
    Object.assign(this, { expression, tokens, end, strict, index: 0 });
  }

  peek(ahead = 0) {
    return this.tokens[this.index + ahead]?.value ?? null;
  }

  fail(message, position = null, hint = "") {
    position ??= this.tokens[this.index]?.position ?? this.end;
    return new MathError(message, position, this.expression, hint);
  }

  take() {
    if (this.index >= this.tokens.length) throw this.fail("unexpected end of expression");
    return this.tokens[this.index++];
  }

  expect(value) {
    if (this.peek() !== value) throw this.fail(`expected ${quote(value)}`);
    return this.take();
  }

  guard(depth) {
    if (depth > MAX_DEPTH) throw this.fail("expression nested too deeply");
  }

  here() {
    return this.index ? this.tokens[this.index - 1].end : 0;
  }

  top() {
    const stops = [null, "\\\\"];
    const first = this.sequence(stops, 0, true);
    if (this.peek() === null) {
      if (first.kind === "blank") throw this.fail("empty expression or group");
      return first;
    }
    const lines = [first];
    while (this.peek() === "\\\\") {
      this.take();
      lines.push(this.sequence(stops, 0, true));
    }
    return this.lines(lines, first.start);
  }

  lines(all, start) {
    const lines = all.filter((line) => line.kind !== "blank");
    if (!lines.length) throw this.fail("empty expression or group", start);
    return lines.length === 1 ? lines[0] : node("lines", "", lines, start, this.here());
  }

  sequence(stops, depth, blank = false) {
    this.guard(depth);
    const items = [];
    const start = this.tokens[this.index]?.position ?? this.end;
    for (;;) {
      const token = this.peek();
      const bar = token === "|" || token === "\\|";
      if (stops.includes(token) && !(bar && this.nestedBar(items))) break;
      if (token === null) throw this.fail("unclosed group or environment");
      if (INFIX.has(token) && items.length) {
        this.take();
        const top = pack(items);
        const bottom = this.sequence(stops, depth + 1);
        return node(INFIX.get(token), "", [top, bottom], start, this.here());
      }
      if (SWITCHES.has(token)) {
        this.take();
        const body = this.sequence(stops, depth + 1);
        items.push(node("font", SWITCHES.get(token), [body], start, this.here()));
        break;
      }
      if (token === "{" && this.peek(1) === "}" && !POSTFIX.includes(this.peek(2))) {
        this.index += 2;
        continue;
      }
      items.push(this.scripts(this.atom(depth), depth));
    }
    if (!items.length) {
      if (blank) return node("blank", "", [], start, start);
      throw this.fail("empty expression or group");
    }
    return pack(items);
  }

  nestedBar(items) {
    const following = this.peek(1);
    if (following === null || BAR_ENDS.includes(following)) return false;
    const kind = symbol(ALIASES.get(following) ?? following)[1];
    if (["bin", "rel", "punct"].includes(kind) && following !== "-") return false;
    return opensBar(items);
  }

  scripts(base, depth) {
    const ops = [];
    const kids = [base];
    const seen = new Set();
    while (POSTFIX.includes(this.peek())) {
      const op = this.take();
      const mark = "!'".includes(op.value);
      if (base.kind === "sym" && ["+", "-", "/", "=", "<", ">", ",", ";", ":"].includes(base.value)) {
        throw this.fail(`${mark ? "postfix operator" : "script"} requires a base`, op.position);
      }
      if (mark) {
        let count = 1;
        for (; this.peek() === op.value; count++) this.take();
        ops.push(op.value + count);
        continue;
      }
      if (seen.has(op.value)) {
        throw this.fail(
          "duplicate script on one base; group nested scripts",
          op.position,
          "use braces, for example x^{2^3}",
        );
      }
      seen.add(op.value);
      const arg = this.argument(depth, true);
      const count = op.value === "^" ? primes(arg) : 0;
      if (count) {
        ops.push(`'${count}`);
        seen.delete("^");
        continue;
      }
      ops.push(op.value);
      kids.push(arg);
    }
    return ops.length ? node("script", ops.join(" "), kids, base.start, this.here()) : base;
  }

  argument(depth, script = false) {
    const token = this.peek();
    const missing = "use braces around a compound or missing script";
    if (token === "{") {
      this.take();
      const result = this.sequence(["}"], depth + 1);
      this.expect("}");
      return result;
    }
    if (token === null || ["}", "&", "\\\\", "\\end", "\\right", ")", "]", "^", "_"].includes(token)) {
      throw this.fail(script ? missing : "expected braced argument");
    }
    if (isDigit(token[0]) && token.length > 1) {
      if (script) throw this.fail(missing, null, `did you mean {${token}}?`);
      const { position, end } = this.tokens[this.index];
      this.tokens.splice(
        this.index, 1,
        { value: token[0], position, end: position + 1, raw: "" },
        { value: token.slice(1), position: position + 1, end, raw: "" },
      );
    }
    if (script && ["'", "!", "(", "[", "|", "\\left", ",", "="].includes(token)) throw this.fail(missing);
    this.guard(depth + 1);
    return this.atom(depth + 1);
  }

  fence(opening, depth, sized) {
    let opened = OPENERS.get(opening.value);
    let body;
    let closing;
    if (sized) {
      body = this.sequence(["\\right"], depth + 1);
      this.expect("\\right");
      closing = this.take();
      if (!CLOSERS.has(closing.value)) throw this.fail("unsupported sized delimiter", closing.position);
    } else if (opening.value === "|" || opening.value === "\\|") {
      const double = opening.value === "|" && this.peek() === "|";
      if (double) {
        this.take();
        opened = "||";
      }
      body = this.sequence([opening.value], depth + 1);
      this.take();
      if (double) this.expect("|");
      return node("fence", `${opened} ${opened}`, [body], opening.position, this.here());
    } else {
      const stops = "([".includes(opening.value) ? [")", "]"] : [FENCES.get(opening.value)[0]];
      body = this.sequence(stops, depth + 1, true);
      closing = this.take();
    }
    const pairs = { "(": ")", "[": "]", "{": "}", "<": ">" };
    const natural = pairs[opened] ?? opened;
    const closed = pairs[CLOSERS.get(closing.value)] ?? CLOSERS.get(closing.value);
    const interval = ["(", "["].includes(opened) && [")", "]"].includes(closed) && isInterval(body);
    if (closed !== natural && !interval && opened !== "." && closed !== ".") {
      throw this.fail(`expected a delimiter that matches ${quote(opening.value)}`, closing.position);
    }
    return node("fence", `${opened} ${closed}`, [body], opening.position, this.here());
  }

  barCloses(bar) {
    if (["_", "^"].includes(this.peek())) return false;
    const opens = ["(", "[", "{", "\\{", "\\left", "\\begin", "\\langle"];
    const closes = [")", "]", "}", "\\}", "\\right", "\\end", "\\rangle"];
    let depth = 0;
    for (let index = this.index; index < this.tokens.length; index++) {
      const { value } = this.tokens[index];
      if (depth === 0 && value === bar) {
        return index > this.index || ![null, bar].includes(this.peek(1));
      }
      if (depth === 0 && (value === "&" || value === "\\\\" || closes.includes(value))) return false;
      depth += opens.includes(value) - closes.includes(value);
    }
    return false;
  }

  environment(opening, depth) {
    const name = opening.raw;
    const at = opening.position;
    let kind;
    if (CASES.has(name)) kind = "cases";
    else if (MATRICES.has(name)) kind = "matrix";
    else if (LINES.has(name)) kind = "lines";
    else throw this.fail(`unsupported environment ${quote(name)}`, at);
    this.guard(depth + 1);
    const rows = [[]];
    let separator;
    for (;;) {
      rows.at(-1).push(this.sequence(["&", "\\\\", "\\end"], depth + 1, true));
      separator = this.take();
      if (separator.value === "&") continue;
      if (separator.value === "\\end") break;
      if (this.peek() === "\\end") {
        separator = this.take();
        break;
      }
      rows.push([]);
    }
    if (separator.raw !== name) throw this.fail(`expected end of ${quote(name)}`, separator.position);
    if (kind === "lines") {
      const merged = [];
      for (const row of rows) {
        const items = row
          .filter((cell) => cell.kind !== "blank")
          .flatMap((cell) => (cell.kind === "seq" ? cell.kids : [cell]));
        if (items.length) merged.push(pack(items));
      }
      return this.lines(merged, at);
    }
    let width = rows[0].length;
    if (kind === "cases") {
      if (rows.some((row) => row.length > 2) || (width !== 2 && rows.length === 1)) {
        throw this.fail("cases requires a value and condition in each row", at);
      }
      for (const row of rows) if (row.length === 1) row.push(node("blank"));
      width = 2;
    }
    if (rows.flat().every((cell) => cell.kind === "blank")) throw this.fail("empty matrix", at);
    if (name === "array" || name === "smallmatrix" || !this.strict) {
      width = Math.max(...rows.map((row) => row.length));
      for (const row of rows) while (row.length < width) row.push(node("blank"));
    }
    if (rows.some((row) => row.length !== width)) {
      throw this.fail("matrix rows must have equal numbers of columns", at);
    }
    return node(kind, name, rows.flat(), at, this.here(), width);
  }

  atom(depth) {
    this.guard(depth);
    const item = this.take();
    const at = item.position;
    const token = ALIASES.get(item.value) ?? item.value;
    const make = (kind, value = "", ...kids) => node(kind, value, kids, at, this.here());
    if (FENCES.has(token)) return this.fence(item, depth, false);
    if (token === "|" || token === "\\|") {
      if (this.barCloses(token)) return this.fence(item, depth, false);
      return make("sym", token === "|" ? "|" : "||");
    }
    if (token === "\\left") {
      const delimiter = this.take();
      if (!OPENERS.has(delimiter.value)) {
        throw this.fail("unsupported sized delimiter", delimiter.position);
      }
      return this.fence(delimiter, depth, true);
    }
    if (token === "{") {
      if (this.peek() === "}") {
        this.take();
        return make("blank");
      }
      const inner = this.sequence(["}"], depth + 1);
      this.expect("}");
      return make("group", "", inner);
    }
    if (["\\frac", "\\dfrac", "\\tfrac", "\\cfrac", "\\nicefrac", "\\sfrac"].includes(token)) {
      const top = this.argument(depth);
      return make("frac", "", top, this.argument(depth));
    }
    if (["\\binom", "\\dbinom", "\\tbinom"].includes(token)) {
      const top = this.argument(depth);
      return make("binom", "", top, this.argument(depth));
    }
    if (token === "\\sqrt") {
      const index = this.optional(depth);
      const radicand = this.argument(depth);
      return make("root", "", radicand, ...(index ? [index] : []));
    }
    if (token === "'" && this.index > 1 && "{'".includes(this.tokens[this.index - 2].value)) {
      return make("sym", "\\prime");
    }
    if (token === "\\text") return make("text", item.raw);
    if (token === "\\tag") return make("tag", item.raw);
    if (token === "\\operatorname") return make("op", item.raw);
    if (token === "\\begin") return this.environment(item, depth);
    if (FONTS.has(token)) return make("font", FONTS.get(token), this.argument(depth));
    if (ACCENTS.has(token)) return make("accent", ACCENTS.get(token), this.argument(depth));
    if (TRANSPARENT.has(token)) return grouped(this.argument(depth));
    if (["\\overset", "\\stackrel", "\\underset"].includes(token)) {
      const label = this.argument(depth);
      const base = this.argument(depth);
      return make(token === "\\underset" ? "under" : "over", "", base, label);
    }
    if (token === "\\underbrace" || token === "\\overbrace") {
      const below = token === "\\underbrace";
      const base = this.argument(depth);
      if (this.peek() === (below ? "_" : "^")) {
        this.take();
        const label = this.argument(depth, true);
        return make(below ? "under" : "over", "", base, label);
      }
      return grouped(base);
    }
    if (XARROWS.has(token)) {
      const below = this.optional(depth);
      const above = this.argument(depth);
      const arrow = make("over", "", make("sym", XARROWS.get(token)), above);
      return below ? make("under", "", arrow, below) : arrow;
    }
    if (token === "\\boxed" || token === "\\fbox") return make("box", "", this.argument(depth));
    if (["\\cancel", "\\bcancel", "\\xcancel", "\\sout"].includes(token)) {
      return make("cancel", "", this.argument(depth));
    }
    if (token === "\\substack") {
      this.expect("{");
      const rows = [this.sequence(["}", "\\\\"], depth + 1, true)];
      while (this.peek() === "\\\\") {
        this.take();
        rows.push(this.sequence(["}", "\\\\"], depth + 1, true));
      }
      this.expect("}");
      return this.lines(rows, at);
    }
    if (token === "\\pmod" || token === "\\pod") {
      const inner = this.argument(depth);
      const items = [
        ...(token === "\\pmod" ? [make("sym", "\\bmod")] : []),
        ...(inner.kind === "seq" ? inner.kids : [inner]),
      ];
      return make("fence", "( )", items.length === 1 ? items[0] : make("seq", "", ...items));
    }
    if (token === "\\not") {
      const target = this.atom(depth + 1);
      if (target.kind === "sym" && NEGATED.has(target.value)) {
        return make("sym", NEGATED.get(target.value));
      }
      return make("not", "", target);
    }
    if (LIMITS.has(token)) return make("big", token);
    if (FUNCTIONS.has(token)) return make("fn", token);
    if (SYMBOLS.has(token) || GREEK.has(token)) return make("sym", token);
    if (/^[a-zA-Z]$/.test(token)) return make("id", token);
    if (isDigit(token[0]) || (token[0] === "." && token.length > 1)) {
      return make("num", token.replaceAll("{,}", ","));
    }
    if (!this.strict) {
      if (/^\\\p{L}+$/u.test(token) && token !== "\\right" && token !== "\\end") {
        return make("unknown", token.slice(1));
      }
      if (!["}", ")", "]", "&", "^", "_"].includes(token) && !token.startsWith("\\")) {
        return make("unknown", token);
      }
    }
    throw this.fail(`unsupported or misplaced token ${quote(item.value)}`, at);
  }

  optional(depth) {
    if (this.peek() !== "[") return null;
    this.take();
    const inside = this.sequence(["]"], depth + 1);
    this.expect("]");
    return inside;
  }
}

/** Quote like Python's repr, so both engines give the same message. */
function quote(text) {
  const body = text.replaceAll("\\", "\\\\");
  return body.includes("'") ? `"${body}"` : `'${body}'`;
}

function pack(items) {
  return items.length === 1 ? items[0] : node("seq", "", items, items[0].start, items.at(-1).end);
}

const grouped = (item) =>
  item.kind === "seq" ? node("group", "", [item], item.start, item.end) : item;

function opensBar(items) {
  const last = items.at(-1);
  if (!last) return true;
  return last.kind === "sym" && ["bin", "rel", "punct"].includes(symbol(last.value)[1]);
}

function isInterval(body) {
  const marks = [",", ";", "\\ldots", "\\cdots"];
  return body.kind === "seq" && body.kids.some((k) => k.kind === "sym" && marks.includes(k.value));
}

function primes(item) {
  let count = 0;
  for (let part of item.kind === "seq" ? item.kids : [item]) {
    if (part.kind === "script" && /^'\d+$/.test(part.value)) {
      count += Number(part.value.slice(1));
      part = part.kids[0];
    }
    if (part.kind !== "sym" || part.value !== "\\prime") return 0;
    count++;
  }
  return count;
}

/** Parse LaTeX into a tree of plain objects. */
export function parse(expression, { macros, strict = true } = {}) {
  if (typeof expression !== "string") throw new TypeError("expression must be a string");
  if (expression.length > MAX_LENGTH) {
    throw new MathError(`expression exceeds ${MAX_LENGTH} characters`, MAX_LENGTH, expression);
  }
  let start = expression.length - expression.trimStart().length;
  let end = expression.trimEnd().length;
  if (start === expression.length) throw new MathError("empty expression", start, expression);
  const text = expression.slice(start, end);
  for (const [left, right] of WRAPPERS) {
    if (!text.startsWith(left)) continue;
    if (!text.endsWith(right) || text.length < left.length + right.length) {
      throw new MathError("unmatched math delimiter", start, expression);
    }
    start += left.length;
    end -= right.length;
    break;
  }
  const lexer = new Lexer(expression, macros);
  return new Parser(expression, lexer.expand(lexer.scan(expression, start, end)), end, strict).top();
}

// -- speech -------------------------------------------------------------------
const PAUSE = "\ue000";
const APPLIED = ["f", "g", "h", "F", "G", "H", "P", "\\Gamma"];
const MARKS = table({
  "\\times": "\\star", "\\star": "\\star", "\\dagger": "\\dagger", "+": "+", "-": "-",
  "\\perp": "\\perp", "\\parallel": "\\parallel", "\\ddagger": "\\ddagger",
});
const INVERTIBLE = "sin cos tan cot sec csc sinh cosh tanh coth".split(" ").map((name) => `\\${name}`);

const slots = (template, values) => template.replace(/\{(\d)\}/g, (_, index) => values[index]);
const fill = (template, ...values) => slots(template.replaceAll(",", PAUSE), values);
const strip = (text) => text.replace(/^[\ue000 ]+|[\ue000 ]+$/g, "");

function symbolClass(item) {
  if (!item) return "edge";
  if (item.kind === "sym") return SYMBOLS.has(item.value) ? symbol(item.value)[1] : "ord";
  if (item.kind === "script" && item.kids[0].kind === "sym") {
    const kind = symbolClass(item.kids[0]);
    return kind === "bin" || kind === "rel" ? kind : "ord";
  }
  if (item.kind === "over" || item.kind === "under") {
    return symbolClass(item.kids[0]) === "rel" ? "rel" : "ord";
  }
  return "ord";
}
const juxtaposed = (item) => symbolClass(item) === "ord";
const closes = (item) => ["edge", "rel", "punct"].includes(symbolClass(item));
const isMinus = (item) => item.kind === "sym" && item.value === "-";

function atomic(item) {
  if (item.kind === "num" || item.kind === "id") return true;
  if (item.kind === "sym") return symbolClass(item) === "ord";
  return ["font", "accent"].includes(item.kind) && ["num", "id"].includes(item.kids[0].kind);
}
const simple = (item) =>
  item.kind === "seq"
    ? item.kids.length === 2 && isMinus(item.kids[0]) && atomic(item.kids[1])
    : atomic(item);
const numbered = (forms, count) => (count <= 3 ? forms[count - 1] : fill(forms[3], count));

function splitScripts(item) {
  const found = {};
  let next = 1;
  for (const op of item.value.split(" ")) if ("^_".includes(op)) found[op] = item.kids[next++];
  return found;
}

function chunk(kids, size) {
  const rows = [];
  for (let index = 0; index < kids.length; index += size) rows.push(kids.slice(index, index + size));
  return rows;
}

class Speaker {
  constructor(lang = "en", { capitals = false, explicit = false } = {}) {
    this.table = language(lang);
    this.t = this.table.natural;
    this.capitals = capitals;
    this.explicit = explicit;
  }

  word(command) {
    return this.table.short[command] ?? this.table.words[command];
  }

  say(item) {
    return this.item(item, null, null, "");
  }

  short(item) {
    return !this.explicit && simple(item);
  }

  scoped(key, item, after) {
    const placeholder = item.kind === "sym" && item.value === "\\cdot" && !this.explicit;
    if ((this.short(item) || placeholder) && closes(after)) return fill(this.t[`${key}.simple`], this.say(item));
    return fill(this.t[key], this.say(item));
  }

  item(item, before, after, context) {
    return this[item.kind](item, before, after, context);
  }

  seq({ kids }, before, after, context) {
    const said = [];
    for (let index = 0; index < kids.length; index++) {
      const applied = this.application(kids, index, after);
      if (applied) {
        said.push(applied);
        index++;
        continue;
      }
      said.push(this.item(kids[index], kids[index - 1] ?? before, kids[index + 1] ?? after, context));
    }
    return said.join(" ");
  }

  application(kids, index, after) {
    const argument = kids[index + 1];
    if (argument?.kind !== "fence" || argument.value !== "( )") return "";
    const beyond = kids[index + 2] ?? after;
    const head = kids[index];
    const core = head.kind === "script" ? head.kids[0] : head;
    const named = (core.kind === "id" || core.kind === "sym") && APPLIED.includes(core.value);
    const called = core.kind === "fn" || core.kind === "op";
    if (!called && !named) return "";
    const name = called ? this.function(head) : this.say(head);
    if (this.short(argument.kids[0]) && !juxtaposed(beyond)) {
      return fill(this.t.of, name.replace(/[\ue000 ]+$/, ""), this.say(argument.kids[0]));
    }
    if (core.kind === "fn") {
      return `${fill(this.t.apply, name)} ${this.item(argument, head, beyond, "")}`;
    }
    return "";
  }

  num({ value }) { return value; }
  text({ value }) { return value; }
  unknown({ value }) { return value; }
  blank() { return this.t.blank; }
  tag({ value }) { return `${PAUSE} ${fill(this.t.tag, value)}`; }

  id({ value }) {
    return this.capitals && value !== value.toLowerCase() ? fill(this.table.capital, value) : value;
  }

  sym({ value }, before, after, context) {
    if (GREEK.has(value)) {
      const [, name, variant] = GREEK.get(value);
      const said = this.table.greek[name];
      return variant ? fill(this.table[variant], said) : said;
    }
    if (value === "|" || value === "\\mid") {
      let key = { "(": "given", "{": "suchthat" }[context];
      if (value === "\\mid" && !key) key = "divides";
      return this.t[key ?? "bar"];
    }
    if (value === "||") return this.t.dbar;
    if (value === "-" && !juxtaposed(before)) return this.t.neg;
    if (value === "\\cdot" && !before && !after) return this.t.dot;
    if (value === "." && !after && before) return PAUSE;
    if ((value === "\\to" || value === "\\rightarrow") && context === "lim") return this.t.approaches;
    return this.word(value);
  }

  fn({ value }, before, after) {
    return juxtaposed(after) ? fill(this.t.apply, this.word(value)) : this.word(value);
  }

  op({ value }, before, after) {
    return juxtaposed(after) ? fill(this.t.apply, value) : value;
  }

  big(item, before, after) {
    return this.limits(item, null, null, after);
  }

  group({ kids }, before, after, context) {
    return this.item(kids[0], before, after, context);
  }

  frac({ kids: [top, bottom] }, before, after) {
    const gap = juxtaposed(after) ? ` ${PAUSE}` : "";
    if (top.kind === "num" && bottom.kind === "num" && !this.explicit) {
      const known = this.table.halves[`${top.value}/${bottom.value}`];
      if (known) return known + gap;
    }
    const derivative = this.derivative(top, bottom);
    if (derivative) return derivative + gap;
    const core = before?.kind === "script" ? before.kids[0] : before;
    const clear = (core?.kind === "big" || !juxtaposed(before)) && !juxtaposed(after);
    if (this.short(top) && this.short(bottom) && clear) {
      const text = fill(this.t["frac.simple"], this.say(top), this.say(bottom));
      return text + (symbolClass(after) === "bin" ? PAUSE : "");
    }
    return fill(this.t.frac, this.say(top), this.say(bottom));
  }

  derivative(top, bottom) {
    const isD = (item) => {
      if (item.kind === "script" && item.value === "^") item = item.kids[0];
      if (item.kind === "font" && item.value === "roman") item = item.kids[0];
      return (item.kind === "id" && item.value === "d") || item.value === "\\partial";
    };
    const plain = (item) => atomic(item.kind === "script" ? item.kids[0] : item);
    if (this.explicit || bottom.kind !== "seq" || bottom.kids.length !== 2) return "";
    const parts = top.kind === "seq" ? top.kids : [top];
    if (!isD(parts[0]) || !isD(bottom.kids[0]) || bottom.kids[0].kind === "script") return "";
    if (parts.length > 2 || !parts.slice(1).every(plain) || !plain(bottom.kids[1])) return "";
    return strip(fill(this.t.deriv, this.say(top), this.say(bottom)));
  }

  binom({ kids: [top, bottom] }, before, after) {
    const clear = !juxtaposed(before) && closes(after);
    const key = this.short(top) && this.short(bottom) && clear ? "binom.simple" : "binom";
    return fill(this.t[key], this.say(top), this.say(bottom));
  }

  root({ kids: [radicand, index] }, before, after) {
    if (!index) return this.scoped("sqrt", radicand, after);
    if (index.kind === "num" && index.value === "3") return this.scoped("cbrt", radicand, after);
    return fill(this.t.nroot, this.say(index), this.say(radicand));
  }

  fence({ value, kids: [body] }, before, after) {
    const [opening, closing] = value.split(" ");
    if (value === "| |") return this.scoped("abs", body, after);
    if (value === "|| ||") return this.scoped("norm", body, after);
    if (opening === "floor" || opening === "ceil") return fill(this.t[opening], this.say(body));
    const inner = this.item(body, null, null, opening);
    if (closing === "|" && opening === ".") return fill(this.t.evaluated, inner);
    const names = { ...this.table.fences, ".": "", "|": this.t.bar, "||": this.t.dbar };
    return `${names[opening]} ${inner} ${names[closing]}`.trim();
  }

  font({ value, kids: [body] }, before, after, context) {
    if (value === "roman") {
      const items = body.kind === "seq" ? body.kids : [body];
      if (items.length > 1 && items.every((item) => item.kind === "id")) {
        return items.map((item) => item.value).join("");
      }
    }
    if (value === "roman" || value === "italic") return this.item(body, before, after, context);
    if (value === "blackboard bold" && body.kind === "id" && context !== "base" && !this.explicit) {
      if (body.value in this.table.sets) return this.table.sets[body.value];
    }
    return fill(this.t[this.short(body) ? "font" : "font.long"], this.table.fonts[value], this.say(body));
  }

  accent({ value, kids: [body] }) {
    const names = this.table.accents;
    if (atomic(body) && !this.explicit) {
      if (value === "vector") return fill(this.t.vector, this.say(body));
      return fill(this.t.accent, names[value === "overline" ? "bar" : value], this.say(body));
    }
    return fill(this.t["accent.long"], names[value], this.say(body));
  }

  over({ kids }) { return fill(this.t.above, this.say(kids[0]), this.say(kids[1])); }
  under({ kids }) { return fill(this.t.below, this.say(kids[0]), this.say(kids[1])); }
  not({ kids }) { return fill(this.t.not, this.say(kids[0])); }
  box({ kids }) { return fill(this.t.boxed, this.say(kids[0])); }
  cancel({ kids }) { return fill(this.t.cancel, this.say(kids[0])); }

  script(item, before, after) {
    const [base] = item.kids;
    if (base.kind === "fn" || base.kind === "op") {
      const name = this.function(item);
      return juxtaposed(after) ? fill(this.t.apply, name) : name;
    }
    const { _: low, "^": high } = splitScripts(item);
    const plain = item.value.split(" ").every((op) => "^_".includes(op));
    if (base.kind === "big" && plain) return this.limits(base, low, high, after);
    if (base.kind === "fence" && base.value === ". |" && plain && low) {
      let body = this.say(base.kids[0]);
      if (!["edge", "rel"].includes(symbolClass(before))) {
        body = `${this.table.fences["["]} ${body} ${this.table.fences["]"]}`;
      }
      if (high) return fill(this.t.evalft, body, this.say(low), this.say(high)) + PAUSE;
      return fill(this.t.evalat, body, this.say(low)) + PAUSE;
    }
    return this.attach(this.item(base, before, item.kids[1] ?? null, "base"), item, after);
  }

  attach(base, item, after) {
    const said = [base];
    const ops = item.value.split(" ");
    let next = 1;
    ops.forEach((op, position) => {
      const last = position === ops.length - 1;
      if ("'!".includes(op[0])) {
        said.push(numbered(op[0] === "'" ? this.t.prime : this.t.fact, Number(op.slice(1))));
        return;
      }
      const arg = item.kids[next++];
      const tight = last && closes(after);
      if (op === "^") {
        said.push(this.power(arg, tight));
      } else if (this.short(arg)) {
        said.push(fill(this.t["sub.simple"], this.say(arg)), tight || !last ? "" : PAUSE);
      } else {
        said.push(fill(this.t.sub, this.say(arg)));
      }
    });
    return said.filter(Boolean).join(" ");
  }

  power(arg, tight) {
    const gap = tight ? "" : PAUSE;
    if (arg.kind === "num" && (arg.value === "2" || arg.value === "3")) return this.t[`pow${arg.value}`];
    if (arg.kind === "sym") {
      if (arg.value === "\\circ" || arg.value === "\\degree") return this.t.degrees;
      if (arg.value === "\\top") return this.t.transpose;
      if (MARKS.has(arg.value)) return fill(this.t.mark, this.word(MARKS.get(arg.value))) + gap;
    }
    if (this.short(arg)) return fill(this.t["pow.simple"], this.say(arg)) + gap;
    return fill(this.t.pow, this.say(arg));
  }

  function(item) {
    const base = item.kind === "script" ? item.kids[0] : item;
    const name = base.kind === "op" ? base.value : this.word(base.value);
    if (item.kind !== "script") return name;
    const { _: low, "^": high } = splitScripts(item);
    if (item.value === "^" && INVERTIBLE.includes(base.value) && isMinusOne(high)) {
      return fill(this.t.inverse, name);
    }
    if (item.value === "_" && base.value === "\\log" && this.short(low)) {
      return fill(this.t.logbase, name, this.say(low));
    }
    return this.attach(name, item, item);
  }

  limits(item, low, high, after) {
    const name = this.word(item.value);
    let text;
    if (low && high) text = fill(this.t.from_to, name, this.say(low), this.say(high));
    else if (low && item.value.startsWith("\\lim")) {
      text = fill(this.t.as, name, this.item(low, null, null, "lim"));
    } else if (low) text = fill(this.t.over, name, this.say(low));
    else if (high) text = fill(this.t.upto, name, this.say(high));
    else text = fill(this.t.bigop, name);
    const followed = juxtaposed(after) || (after && isMinus(after) && (low || high));
    if (followed) return `${text} ${fill(this.t.conn)}`;
    return text + (symbolClass(after) === "bin" && (low || high) ? PAUSE : "");
  }

  matrix(item, before, after) {
    const rows = chunk(item.kids, item.cols);
    const key = MATRICES.get(item.value).startsWith("determinant") ? "det" : "matrix";
    const said = [fill(this.t[key], rows.length, item.cols), PAUSE];
    const label = item.cols > 1 && item.kids.some((cell) => !simple(cell) && cell.kind !== "blank");
    rows.forEach((row, index) => {
      const cells = row.map((cell, column) =>
        label ? fill(this.t.column, column + 1, this.say(cell)) : this.say(cell),
      );
      said.push(fill(this.t.row, index + 1, cells.join(`${PAUSE} `)) + PAUSE);
    });
    said.push(this.t["matrix.end"]);
    return said.join(" ") + (after ? PAUSE : "");
  }

  cases({ kids }) {
    const pairs = chunk(kids, 2);
    const said = [fill(this.t.cases, pairs.length), PAUSE];
    pairs.forEach(([value, condition], index) => {
      const first = condition.kind === "seq" ? condition.kids[0] : condition;
      const key = first.kind === "text" || first.kind === "blank" ? "case.text" : "case";
      const words = condition.kind === "blank" ? "" : this.say(condition);
      said.push(fill(this.t[key], index + 1, this.say(value), words) + PAUSE);
    });
    return [...said, this.t["cases.end"]].join(" ");
  }

  lines({ kids }) {
    return kids.map((kid, index) => fill(this.t.line, index + 1, this.say(kid))).join(`${PAUSE} `);
  }
}

const FENCE_NAMES = {
  "(": "parenthesis", ")": "parenthesis", "[": "bracket", "]": "bracket", "{": "brace",
  "}": "brace", "<": "angle bracket", ">": "angle bracket", "|": "vertical bar",
  "||": "double vertical bar", floor: "floor", ceil: "ceiling", ".": "invisible delimiter",
};

/** English reading with an audible marker for every boundary. */
class StructuredSpeaker extends Speaker {
  word(command) { return this.table.words[command]; }
  seq({ kids }) { return kids.map((kid) => this.say(kid)).join(" "); }
  text({ value }) { return `start text ${value} end text`; }
  tag({ value }) { return `start tag ${value} end tag`; }
  blank() { return "blank"; }
  unknown({ value }) { return `unknown command ${value} end command`; }
  fn({ value }) { return this.word(value); }
  big({ value }) { return this.word(value); }
  op({ value }) { return `operator ${value} end operator`; }
  group({ kids }) { return `start group ${this.say(kids[0])} end group`; }

  sym({ value }) {
    if (GREEK.has(value)) {
      const [, name, variant] = GREEK.get(value);
      if (variant === "capital") return `capital ${name[0].toUpperCase()}${name.slice(1)}`;
      return variant ? `variant ${name}` : name;
    }
    if (value === "|") return "vertical bar";
    return value === "||" ? "double vertical bar" : this.word(value);
  }

  frac({ kids }) {
    return `start fraction ${this.say(kids[0])} over ${this.say(kids[1])} end fraction`;
  }

  binom({ kids }) {
    return `start binomial ${this.say(kids[0])} choose ${this.say(kids[1])} end binomial`;
  }

  root({ kids }) {
    const order = kids[1] && this.say(kids[1]);
    const label = !order ? "square root" : order === "3" ? "cube root" : `root of order ${order}`;
    return `${label} of ${this.say(kids[0])} end root`;
  }

  fence({ value, kids }) {
    const [opening, closing] = value.split(" ").map((part) => FENCE_NAMES[part]);
    return `open ${opening} ${this.say(kids[0])} close ${closing}`;
  }

  font({ value, kids }) { return `${value} ${this.say(kids[0])} end ${value}`; }

  accent({ value, kids }) {
    const body = this.say(kids[0]);
    if (!["vector", "overline", "underline"].includes(value) && kids[0].kind === "id") {
      return `${body} ${value}`;
    }
    return `${value === "vector" ? "" : "start "}${value} ${body} end ${value}`;
  }

  over({ kids }) { return `start above ${this.say(kids[0])} label ${this.say(kids[1])} end above`; }
  under({ kids }) { return `start below ${this.say(kids[0])} label ${this.say(kids[1])} end below`; }
  not({ kids }) { return `start negation ${this.say(kids[0])} end negation`; }
  box({ kids }) { return `start box ${this.say(kids[0])} end box`; }
  cancel({ kids }) { return `start cancel ${this.say(kids[0])} end cancel`; }

  script(item) {
    const said = [this.say(item.kids[0])];
    const big = item.kids[0].kind === "big";
    let next = 1;
    for (const op of item.value.split(" ")) {
      if ("'!".includes(op[0])) {
        said.push(numbered(op[0] === "'" ? this.t.prime : this.t.fact, Number(op.slice(1))));
        continue;
      }
      const arg = item.kids[next++];
      const words = this.say(arg);
      if (big) {
        const name = op === "_" ? "lower limit" : "upper limit";
        said.push(`${name} ${words} end ${name}`);
      } else if (op === "_") said.push(`subscript ${words} end subscript`);
      else if (arg.kind === "num" && words === "2") said.push("squared");
      else if (arg.kind === "num" && words === "3") said.push("cubed");
      else said.push(`to the power of ${words} end power`);
    }
    return said.join(" ");
  }

  matrix({ value, kids, cols }) {
    const label = MATRICES.get(value);
    const rows = chunk(kids, cols);
    const plural = (count, name) => `${count} ${name}${count === 1 ? "" : "s"}`;
    const body = rows.map((row, index) => {
      const cells = row.map((cell, column) => `column ${column + 1} ${this.say(cell)} end column`);
      return `row ${index + 1} ${cells.join(" ")} end row`;
    });
    return `start ${label} ${plural(rows.length, "row")} ${plural(cols, "column")} ${body.join(" ")} end ${label}`;
  }

  cases({ kids }) {
    const pairs = chunk(kids, 2);
    const body = pairs.map(
      ([value, condition], index) =>
        `case ${index + 1} value ${this.say(value)} end value ` +
        `condition ${this.say(condition)} end condition end case`,
    );
    return `start cases ${pairs.length} ${pairs.length === 1 ? "case" : "cases"} ${body.join(" ")} end cases`;
  }

  lines({ kids }) {
    const body = kids.map((kid, index) => `line ${index + 1} ${this.say(kid)} end line`);
    return `start ${kids.length} lines ${body.join(" ")} end lines`;
  }
}

const isMinusOne = (item) =>
  item?.kind === "seq" && item.kids.length === 2 && isMinus(item.kids[0]) && item.kids[1].value === "1";

function speaker(style = "natural", lang = "en", capitals = false) {
  if (!STYLES.includes(style)) throw new RangeError(`unknown style '${style}'`);
  if (style === "structured" && language(lang).name === "English") return new StructuredSpeaker("en");
  return new Speaker(lang, { capitals, explicit: style === "structured" });
}

function tidy(text) {
  const spaced = text
    .replace(/\s*\ue000(?:\s*\ue000)*/g, `${PAUSE} `)
    .replace(/([:.;,])\ue000/g, "$1")
    .replace(/\s+/g, " ");
  return strip(spaced);
}
const toText = (marked) => tidy(marked).replaceAll(PAUSE, ",");

/** Return the equation as words. */
export function speak(expression, { style, lang, capitals, ...options } = {}) {
  return toText(speaker(style, lang, capitals).say(parse(expression, options)));
}

const escapeXml = (text) =>
  text.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);

/** Return SSML with real pauses at structural breaks. */
export function speakSsml(expression, { style, lang = "en", capitals, pauseMs = 250, ...options } = {}) {
  const marked = tidy(speaker(style, lang, capitals).say(parse(expression, options)));
  const body = marked.split(PAUSE).map(escapeXml).join(`<break time="${Number(pauseMs)}ms" />`);
  return `<speak xmlns="http://www.w3.org/2001/10/synthesis" version="1.0" xml:lang="${language(lang).voice}">${body}</speak>`;
}

// -- exploring ----------------------------------------------------------------
function parts(item) {
  const { kids, kind } = item;
  switch (kind) {
    case "group": return parts(kids[0]);
    case "seq": return kids.map((kid, i) => ["term", [i + 1, kids.length], kid]);
    case "frac": return [["num", [], kids[0]], ["den", [], kids[1]]];
    case "binom": return [["top", [], kids[0]], ["bottom", [], kids[1]]];
    case "root": return [["rad", [], kids[0]], ...(kids[1] ? [["index", [], kids[1]]] : [])];
    case "script": {
      const limit = kids[0].kind === "big";
      const ops = item.value.split(" ").filter((op) => "^_".includes(op));
      const name = (op) => (op === "_" ? (limit ? "lower" : "sub") : limit ? "upper" : "sup");
      return [["base", [], kids[0]], ...ops.map((op, i) => [name(op), [], kids[i + 1]])];
    }
    case "fence": case "font": case "accent": case "box": case "cancel": case "not":
      return kids[0].kind === "seq" ? parts(kids[0]) : [["body", [], kids[0]]];
    case "over": case "under": return [["base", [], kids[0]], ["over", [], kids[1]]];
    case "matrix":
      return kids.map((kid, i) => ["cell", [Math.floor(i / item.cols) + 1, (i % item.cols) + 1], kid]);
    case "cases": return kids.map((kid, i) => [i % 2 ? "cond" : "value", [Math.floor(i / 2) + 1], kid]);
    case "lines": return kids.map((kid, i) => ["line", [i + 1], kid]);
    default: return [];
  }
}

/** Walk through an equation with `into`, `out`, `next` and `previous`. */
export class Explorer {
  constructor(tree, { lang = "en", style = "natural" } = {}) {
    this.tree = tree;
    this.voice = speaker(style, lang);
    this.trail = [];
  }

  get node() {
    const last = this.trail.at(-1);
    return last ? last.siblings[last.index][2] : this.tree;
  }

  get depth() { return this.trail.length; }

  here() {
    const said = toText(this.voice.say(this.node));
    const last = this.trail.at(-1);
    if (!last) return said;
    const [role, numbers] = last.siblings[last.index];
    return `${fill(this.voice.table.roles[role], ...numbers)}: ${said}`;
  }

  into() {
    const siblings = parts(this.node);
    if (!siblings.length) return null;
    this.trail.push({ siblings, index: 0 });
    return this.here();
  }

  out() { return this.trail.pop() ? this.here() : null; }
  next() { return this.#step(1); }
  previous() { return this.#step(-1); }

  #step(by) {
    const last = this.trail.at(-1);
    if (!last?.siblings[last.index + by]) return null;
    last.index += by;
    return this.here();
  }
}

export const explore = (expression, { lang, style, ...options } = {}) =>
  new Explorer(parse(expression, options), { lang, style });

/** Give the shape of a long equation, with its large parts only named. */
export function overview(expression, { lang = "en", ...options } = {}) {
  const voice = speaker("natural", lang);
  const { kinds } = voice.table;
  const leaf = ["sym", "text", "font", "fn", "op", "big", "blank"];
  const brief = (item, before) => {
    if (item.kind === "group") return brief(item.kids[0], before);
    if (atomic(item) || leaf.includes(item.kind)) return voice.item(item, before, null, "");
    if (item.kind === "script" && item.kids.every(atomic)) return voice.item(item, before, null, "");
    if (item.kind === "matrix") return fill(kinds.matrix, item.kids.length / item.cols, item.cols);
    if (item.kind === "cases") return fill(kinds.cases, item.kids.length / 2);
    if (item.kind === "lines") return fill(kinds.lines, item.kids.length);
    if (item.kind === "script" && item.kids[0].kind === "big") {
      return voice.item(item.kids[0], before, null, "");
    }
    return kinds[item.kind] ?? kinds.expr;
  };
  const tree = parse(expression, options);
  if (tree.kind !== "seq") return toText(brief(tree, null));
  const said = tree.kids.map((kid, index) => {
    const before = tree.kids[index - 1] ?? null;
    const joined = before && symbolClass(kid) === "ord" && symbolClass(before) === "ord";
    const big = !["num", "id"].includes(kid.kind) || (before && !atomic(before));
    return (joined && big ? PAUSE : "") + brief(kid, before);
  });
  return toText(said.join(" "));
}

// -- MathML -------------------------------------------------------------------
const VARIANTS = {
  bold: [0x1d400, 0x1d41a, 0x1d7ce], "sans serif": [0x1d5a0, 0x1d5ba, 0x1d7e2],
  monospace: [0x1d670, 0x1d68a, 0x1d7f6], "blackboard bold": [0x1d538, 0x1d552, 0x1d7d8],
  calligraphic: [0x1d49c, 0x1d4b6, 0], fraktur: [0x1d504, 0x1d51e, 0],
};
const holes = (from, to) => Object.fromEntries([...from].map((c, i) => [c, [...to][i]]));
const HOLES = {
  "blackboard bold": holes("CHNPQRZ", "ℂℍℕℙℚℝℤ"),
  calligraphic: holes("BEFHILMRego", "ℬℰℱℋℐℒℳℛℯℊℴ"),
  fraktur: holes("CHIRZ", "ℭℌℑℜℨ"),
};
const ACCENT_CHARS = {
  vector: "→", overline: "‾", underline: "_", hat: "^", bar: "‾", tilde: "~", dot: "˙",
  "double dot": "¨", check: "ˇ",
};
const FENCE_CHARS = {
  "<": ["⟨", "⟨"], ">": ["⟩", "⟩"], "||": ["‖", "‖"], ".": ["", ""],
  floor: ["⌊", "⌋"], ceil: ["⌈", "⌉"],
};
const MATRIX_FENCES = { pmatrix: "()", bmatrix: "[]", Bmatrix: "{}", vmatrix: "||", Vmatrix: "‖‖" };

function styled(char, font) {
  const hole = HOLES[font]?.[char];
  if (hole) return hole;
  const variant = VARIANTS[font];
  if (!variant || !/^[A-Za-z0-9]$/.test(char)) return char;
  const code = char.charCodeAt(0);
  if (code >= 97) return String.fromCodePoint(variant[1] + code - 97);
  if (code >= 65) return String.fromCodePoint(variant[0] + code - 65);
  return variant[2] ? String.fromCodePoint(variant[2] + code - 48) : char;
}

const tag = (name, body, attributes = "") =>
  body === "" ? `<${name}${attributes} />` : `<${name}${attributes}>${body}</${name}>`;
const mo = (char, attributes = "") => tag("mo", escapeXml(char), attributes);
const side = (part, index) =>
  mo((FENCE_CHARS[part] ?? [part, part])[index], ` fence="true" form="${index ? "postfix" : "prefix"}"`);

const MATHML = {
  row(items, font) {
    return items
      .map((item, index) => {
        const prefix = isMinus(item) && !juxtaposed(items[index - 1]);
        return prefix ? mo("−", ' form="prefix"') : MATHML.write(item, font);
      })
      .join("");
  },
  // `wrap` collects a hook so the page can link elements back to the tree.
  write(item, font = "") {
    const markup = MATHML[item.kind](item, font);
    return MATHML.mark ? MATHML.mark(item, markup) : markup;
  },
  seq: ({ kids }, font) => tag("mrow", MATHML.row(kids, font)),
  group: ({ kids: [inner] }, font) =>
    tag("mrow", MATHML.row(inner.kind === "seq" ? inner.kids : [inner], font)),
  num: ({ value }, font) => tag("mn", [...value].map((c) => styled(c, font)).join("")),
  id: ({ value }, font) =>
    tag("mi", styled(value, font), font === "roman" ? ' mathvariant="normal"' : ""),
  text: ({ value }) => tag("mtext", escapeXml(value)),
  tag: ({ value }) => tag("mtext", escapeXml(`(${value})`)),
  unknown: ({ value }) => tag("merror", tag("mtext", escapeXml(value))),
  blank: () => tag("mrow", ""),
  sym({ value }) {
    if (GREEK.has(value)) {
      const [char, , variant] = GREEK.get(value);
      return tag("mi", char, variant === "capital" ? ' mathvariant="normal"' : "");
    }
    if (value === "|" || value === "||") return mo(value === "|" ? "|" : "‖", ' stretchy="false"');
    const [char, kind] = symbol(value);
    return tag(kind === "ord" && /^[\p{L}]+$/u.test(char) ? "mi" : "mo", escapeXml(char));
  },
  fn: ({ value }) => tag("mi", FUNCTIONS.get(value)),
  op: ({ value }) => tag("mi", escapeXml(value), ' mathvariant="normal"'),
  big({ value }) {
    const char = LIMITS.get(value);
    return /^[ -~]+$/.test(char) ? tag("mi", char) : mo(char, ' largeop="true"');
  },
  frac: ({ kids }, font) => tag("mfrac", kids.map((kid) => MATHML.write(kid, font)).join("")),
  binom: ({ kids }, font) => {
    const body = kids.map((kid) => MATHML.write(kid, font)).join("");
    return tag("mrow", mo("(") + tag("mfrac", body, ' linethickness="0"') + mo(")"));
  },
  root: ({ kids }, font) =>
    tag(kids.length === 2 ? "mroot" : "msqrt", kids.map((kid) => MATHML.write(kid, font)).join("")),
  fence({ value, kids }, font) {
    const [opening, closing] = value.split(" ");
    const left = opening === "." ? "" : side(opening, 0);
    return tag("mrow", left + MATHML.write(kids[0], font) + (closing === "." ? "" : side(closing, 1)));
  },
  font({ value, kids: [body] }) {
    if (value === "roman" && body.kind === "seq" && body.kids.every((kid) => kid.kind === "id")) {
      return tag("mi", body.kids.map((kid) => kid.value).join(""), ' mathvariant="normal"');
    }
    return MATHML.write(body, value);
  },
  accent({ value, kids }, font) {
    const wide = ["overline", "underline", "vector"].includes(value);
    const below = value === "underline";
    const mark = mo(ACCENT_CHARS[value], ` stretchy="${wide}"`);
    const attribute = below ? ' accentunder="true"' : ' accent="true"';
    return tag(below ? "munder" : "mover", MATHML.write(kids[0], font) + mark, attribute);
  },
  over: ({ kids }, font) => tag("mover", kids.map((kid) => MATHML.write(kid, font)).join("")),
  under: ({ kids }, font) => tag("munder", kids.map((kid) => MATHML.write(kid, font)).join("")),
  not({ kids }, font) {
    return tag("mrow", MATHML.write(kids[0], font).replace(/^(<\w+[^>]*>)([^<]*)/, "$1$2\u0338"));
  },
  box: ({ kids }, font) => tag("menclose", MATHML.write(kids[0], font), ' notation="box"'),
  cancel: ({ kids }, font) =>
    tag("menclose", MATHML.write(kids[0], font), ' notation="updiagonalstrike"'),
  script(item, font) {
    const { _: low, "^": high } = splitScripts(item);
    const [base] = item.kids;
    const count = (mark) =>
      item.value.split(" ").filter((op) => op[0] === mark)
        .reduce((sum, op) => sum + Math.min(Number(op.slice(1)), 9), 0);
    const primeMarks = "′".repeat(count("'"));
    const limits = base.kind === "big" && !["\\int", "\\iint", "\\iiint", "\\oint"].includes(base.value);
    const names = limits ? ["munder", "mover", "munderover"] : ["msub", "msup", "msubsup"];
    let body = MATHML.write(base, font);
    const raised = high !== undefined || primeMarks;
    if (low || raised) {
      if (low) body += MATHML.write(low, font);
      if (raised) {
        const top = high ? MATHML.write(high, font) : "";
        body += primeMarks && high ? tag("mrow", mo(primeMarks) + top) : top || mo(primeMarks);
      }
      body = tag(low && raised ? names[2] : raised ? names[1] : names[0], body);
    }
    const factorials = "!".repeat(count("!"));
    return factorials ? tag("mrow", body + mo(factorials)) : body;
  },
  table({ kids, cols }, font, align = "") {
    const rows = chunk(kids, cols || 1).map((row) =>
      tag("mtr", row.map((cell) => tag("mtd", MATHML.write(cell, font))).join("")),
    );
    return tag("mtable", rows.join(""), align && ` columnalign="${align}"`);
  },
  matrix(item, font) {
    const fences = MATRIX_FENCES[item.value];
    const body = MATHML.table(item, font);
    return tag("mrow", fences ? side(fences[0], 0) + body + side(fences[1], 1) : body);
  },
  cases: (item, font) => tag("mrow", side("{", 0) + MATHML.table(item, font, "left")),
  lines: (item, font) => MATHML.table(item, font, "left"),
};

/** Return accessible MathML; `mark(node, markup)` may decorate each element. */
export function toMathml(expression, { display = false, lang = "en", mark = null, ...options } = {}) {
  const tree = typeof expression === "string" ? parse(expression, options) : expression;
  const alt = escapeXml(toText(speaker("natural", lang).say(tree))).replaceAll('"', "&quot;");
  MATHML.mark = mark;
  try {
    const body = MATHML.write(tree);
    return `<math xmlns="http://www.w3.org/1998/Math/MathML" display="${display ? "block" : "inline"}" alttext="${alt}">${body}</math>`;
  } finally {
    MATHML.mark = null;
  }
}

const OPEN = "\ue010";
const SPLIT = "\ue011";
const CLOSE = "\ue012";

/**
 * Link every spoken word to the parts of the equation it belongs to.
 * Returns `{ tree, nodes, words: [{ text, start, path }] }`; `path` indexes `nodes`, outermost first.
 */
export function score(expression, { lang, style, ...options } = {}) {
  const tree = typeof expression === "string" ? parse(expression, options) : expression;
  const voice = speaker(style === "structured" ? "natural" : style, lang);
  const nodes = [];
  const read = voice.item.bind(voice);
  voice.item = (item, ...rest) => `${OPEN}${nodes.push(item) - 1}${SPLIT}${read(item, ...rest)}${CLOSE}`;
  const raw = voice.say(tree);
  const found = [];
  const path = [];
  let current = null;
  let start = 0;
  const finish = () => {
    if (current) {
      found.push(current);
      start += current.text.length + 1;
    }
    current = null;
  };
  for (const piece of raw.match(/\ue010\d+\ue011|\ue012|\ue000|\s+|[^\ue000\ue010\ue012\s]+/gu) ?? []) {
    if (piece[0] === OPEN) path.push(Number(piece.slice(1, -1)));
    else if (piece === CLOSE) path.pop();
    else if (/^\s/.test(piece)) finish();
    else if (piece === PAUSE) {
      const word = current ?? found.at(-1);
      if (word && !/[:.;,]$/.test(word.text)) {
        word.text += ",";
        if (!current) start++;
      }
      finish();
    } else if (current) current.text += piece;
    else current = { text: piece, start, path: [...path] };
  }
  finish();
  const last = found.at(-1);
  if (last) last.text = last.text.replace(/,$/, "");
  return { tree, nodes, words: found };
}

// Shared with braille.js and element.js.
export const internals = { SYMBOLS, GREEK, LIMITS, symbolClass, splitScripts, chunk, atomic, speaker, toText, PAUSE };
