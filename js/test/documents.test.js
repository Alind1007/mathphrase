import assert from "node:assert/strict";
import test from "node:test";
import { MathStream, findMath, latexOf, readText, speak } from "../src/index.js";

test("finds math but leaves code and prices alone", () => {
  const text = "$5 now, `$x$`, \\$y\\$ and $a$ or $$b$$ or \\(c\\)\n```\n$z$\n```\n";
  const found = findMath(text).filter((part) => part.kind === "math").map((part) => part.text);
  assert.deepEqual(found, ["a", "b", "c"]);
  assert.equal(findMath(text).map((part) => part.source).join(""), text);
});

test("streams give the same words however they are cut", () => {
  const pieces = ["$x^2$", "$", "$$", "\\(a\\)", "`code`", "```\nx\n```\n", " ", "\n", "word", "$5 ",
    "$n$th", "\\begin{align}a&=b\\end{align}", "\\$", "```math\ny\n```\n", "$\\foo$", "\\", "."];
  let seed = 7;
  const random = (limit) => (seed = (seed * 48271) % 2147483647) % limit;
  for (let round = 0; round < 3000; round++) {
    const text = Array.from({ length: 1 + random(10) }, () => pieces[random(pieces.length)]).join("");
    const stream = new MathStream();
    let output = "";
    for (let at = 0; at < text.length;) {
      const size = 1 + random(6);
      output += stream.feed(text.slice(at, at + size));
      at += size;
    }
    assert.equal(output + stream.flush(), readText(text), JSON.stringify(text));
  }
});

test("options reach the reader", () => {
  assert.equal(readText("$\\R$", { macros: { R: "\\mathbb{R}" }, lang: "fr" }), "l'ensemble des réels");
  assert.equal(readText("bad $x^$"), "bad $x^$");
  assert.throws(() => speak("x", { lang: "xx" }), RangeError);
});

test("reads the TeX behind a KaTeX element", () => {
  const element = { querySelector: () => ({ textContent: "x^2" }) };
  assert.equal(latexOf(element), "x^2");
});
