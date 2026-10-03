// Inline-LaTeX splitting and KaTeX rendering (see components/MathText.tsx).
import katex from "katex";

interface Segment {
  kind: "text" | "math";
  value: string;
}

export function splitMath(text: string): Segment[] {
  const segments: Segment[] = [];
  const pattern = /\$([^$\n]+)\$/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    const index = match.index ?? 0;
    if (index > last) segments.push({ kind: "text", value: text.slice(last, index) });
    segments.push({ kind: "math", value: match[1] ?? "" });
    last = index + match[0].length;
  }
  if (last < text.length) segments.push({ kind: "text", value: text.slice(last) });
  return segments;
}

export function renderLatex(latex: string, displayMode = false): string {
  return katex.renderToString(latex, { throwOnError: false, trust: false, displayMode });
}
