// The Python tests check the same file, so passing here means both engines agree.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import * as m from "../src/index.js";

const rows = readFileSync(new URL("../../tests/golden.jsonl", import.meta.url), "utf8")
  .trimEnd().split("\n").map((line) => JSON.parse(line));

function attempt(run) {
  try {
    return run();
  } catch (error) {
    if (!(error instanceof m.MathError)) throw error;
    return { error: error.detail, position: error.position };
  }
}

const OUTPUTS = {
  structured: (latex) => m.speak(latex, { style: "structured" }),
  ...Object.fromEntries(m.LANGUAGES.map((lang) => [lang, (latex) => m.speak(latex, { lang })])),
  loose: (latex) => m.speak(latex, { strict: false }),
  ssml: (latex) => m.speakSsml(latex),
  mathml: (latex) => m.toMathml(latex),
  braille: (latex) => m.toBraille(latex),
  overview: (latex) => m.overview(latex),
  walk: (latex) => {
    const here = m.explore(latex);
    return "into next into next out next previous into".split(" ").map((step) => here[step]());
  },
};

for (const [name, run] of Object.entries(OUTPUTS)) {
  test(`${name} matches Python`, () => {
    for (const row of rows) assert.deepEqual(attempt(() => run(row.latex)), row[name], row.latex);
  });
}

test("score keeps every word and its position", () => {
  for (const { latex, en } of rows) {
    if (en.error) continue;
    const { words, nodes } = m.score(latex);
    assert.equal(words.map((word) => word.text).join(" "), en);
    for (const word of words) {
      assert.equal(en.slice(word.start, word.start + word.text.length), word.text);
      assert.ok(word.path.every((id) => nodes[id]));
    }
  }
});
