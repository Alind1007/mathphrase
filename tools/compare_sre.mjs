// Compare Braille and spoken contrast pairs with Speech Rule Engine.
//   npm install --no-save mathjax-full@3 speech-rule-engine@4 && node tools/compare_sre.mjs
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { MathError, speak, toBraille } from "../js/src/index.js";

const require = createRequire(import.meta.url);
const { mathjax } = require("mathjax-full/js/mathjax.js");
const { TeX } = require("mathjax-full/js/input/tex.js");
const { liteAdaptor } = require("mathjax-full/js/adaptors/liteAdaptor.js");
const { RegisterHTMLHandler } = require("mathjax-full/js/handlers/html.js");
const { AllPackages } = require("mathjax-full/js/input/tex/AllPackages.js");
const { STATE } = require("mathjax-full/js/core/MathItem.js");
const { SerializedMmlVisitor } = require("mathjax-full/js/core/MmlTree/SerializedMmlVisitor.js");
const { dirname, join } = require("node:path");

process.env.SRE_JSON_PATH = join(dirname(require.resolve("speech-rule-engine/package.json")), "lib", "mathmaps");
const sre = require("speech-rule-engine");

RegisterHTMLHandler(liteAdaptor());
const visitor = new SerializedMmlVisitor();
const packages = AllPackages.filter((name) => name !== "bussproofs");
const page = mathjax.document("", { InputJax: new TeX({ packages }) });
const mathml = (latex) => visitor.visitTree(page.convert(latex, { end: STATE.CONVERT, display: false }));
const lines = (path) =>
  readFileSync(new URL(path, import.meta.url), "utf8").trimEnd().split("\n").map((line) => JSON.parse(line));

await sre.setupEngine({ locale: "nemeth", modality: "braille", domain: "default" });
let same = 0;
let different = 0;
let refused = 0;
for (const { latex, en } of lines("../tests/golden.jsonl")) {
  if (en.error) continue;
  let cells;
  try {
    cells = toBraille(latex);
  } catch (error) {
    if (!(error instanceof MathError)) throw error;
    refused++;
    continue;
  }
  if (cells === sre.toSpeech(mathml(latex)).replace(/^⠀+|⠀+$/g, "")) same++;
  else {
    different++;
    if (process.argv.includes("--show")) console.log(latex, cells, sre.toSpeech(mathml(latex)));
  }
}
console.log(`Braille: ${same} identical, ${different} different, ${refused} not supported by Mathphrase`);

const pairs = lines("../examples/contrast_pairs.jsonl");
const distinct = (read) => pairs.filter(({ left, right }) => read(left) !== read(right)).length;
for (const domain of ["clearspeak", "mathspeak"]) {
  await sre.setupEngine({ locale: "en", modality: "speech", domain, markup: "none" });
  console.log(`${domain}: ${distinct((latex) => sre.toSpeech(mathml(latex)))} of ${pairs.length} pairs differ as plain text`);
}
console.log(`Mathphrase natural: ${distinct((latex) => speak(latex))} of ${pairs.length} pairs differ as plain text`);
