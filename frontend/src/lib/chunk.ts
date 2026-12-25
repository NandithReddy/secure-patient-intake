import type { Span } from "../api";

export interface Chunk {
  text: string;
  span?: Span;
  key: string;
}

/** Split text into alternating plain / PHI chunks so each span can animate in. */
export function chunk(text: string, spans: Span[]): Chunk[] {
  const out: Chunk[] = [];
  const sorted = [...spans].sort((a, b) => a.start - b.start);
  let cursor = 0;
  sorted.forEach((s, i) => {
    if (s.start > cursor) {
      out.push({ text: text.slice(cursor, s.start), key: `p${i}` });
    }
    // Overlapping spans would rewind the cursor and duplicate text; skip any
    // span that starts before we've caught up.
    if (s.start >= cursor) {
      out.push({ text: text.slice(s.start, s.end), span: s, key: `s${i}` });
      cursor = s.end;
    }
  });
  if (cursor < text.length) out.push({ text: text.slice(cursor), key: "tail" });
  return out;
}
