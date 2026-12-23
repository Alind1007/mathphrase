export type Language = "en" | "es" | "fr" | "de" | "hi";
export type Style = "natural" | "structured";
export type Macros = Record<string, string | [argumentCount: number, body: string]>;

export interface ParseOptions {
  /** Extra commands, for example `{ R: "\\mathbb{R}" }`. */
  macros?: Macros;
  /** `false` reads unknown commands by name instead of throwing. Default `true`. */
  strict?: boolean;
}
export interface SpeakOptions extends ParseOptions {
  lang?: Language | string;
  style?: Style;
  /** Say "capital A" for A. */
  capitals?: boolean;
}
export interface Node {
  kind: string;
  value: string;
  kids: Node[];
  start: number;
  end: number;
  cols: number;
}
export interface Segment {
  kind: "text" | "code" | "comment" | "math";
  text: string;
  source: string;
  start: number;
  display: boolean;
}
export interface Word {
  text: string;
  start: number;
  /** Indexes into `nodes`, outermost part first. */
  path: number[];
}

export class MathError extends Error {
  detail: string;
  hint: string;
  position: number;
  line: number;
  column: number;
}

export const version: string;
export const LANGUAGES: Language[];
export const STYLES: Style[];
export const MAX_LENGTH: number;
export const MAX_DEPTH: number;

export function parse(latex: string, options?: ParseOptions): Node;
export function speak(latex: string, options?: SpeakOptions): string;
export function speakSsml(latex: string, options?: SpeakOptions & { pauseMs?: number }): string;
export function toMathml(
  latex: string | Node,
  options?: ParseOptions & {
    display?: boolean;
    lang?: string;
    mark?: ((node: Node, markup: string) => string) | null;
  },
): string;
export function toBraille(latex: string, options?: ParseOptions): string;
export function overview(latex: string, options?: ParseOptions & { lang?: string }): string;
export function score(
  latex: string | Node,
  options?: SpeakOptions,
): { tree: Node; nodes: Node[]; words: Word[] };
export function language(code: string): Record<string, any>;

export class Explorer {
  constructor(tree: Node, options?: { lang?: string; style?: Style });
  readonly node: Node;
  readonly depth: number;
  here(): string;
  into(): string | null;
  out(): string | null;
  next(): string | null;
  previous(): string | null;
}
export function explore(latex: string, options?: SpeakOptions): Explorer;

export class MathStream {
  constructor(options?: SpeakOptions);
  feed(chunk: string): string;
  flush(): string;
}
export function findMath(text: string): Segment[];
export function readText(text: string, options?: SpeakOptions): string;

export function define(name?: string): void;
export function enhance(root?: ParentNode, options?: { lang?: string; selector?: string }): number;
export function latexOf(element: Element): string | null;
export function linkedMathml(tree: Node, options?: object): { markup: string; nodes: Node[] };
export function say(
  text: string,
  options?: { lang?: string; rate?: number; voice?: any; onWord?: (index: number) => void },
): Promise<void>;
export const MathPhraseElement: any;
