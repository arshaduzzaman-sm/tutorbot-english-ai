/** Turns transformers.js word chunks into the timings the API expects (pure, unit-tested). */
export type Chunk = { text: string; timestamp: [number, number | null] };
export type Word = { word: string; start: number; end: number };

const round = (n: number) => Math.round(n * 100) / 100;

export function toWords(chunks: Chunk[], duration: number): Word[] {
  const out: Word[] = [];
  let last = 0;
  chunks.forEach((c, i) => {
    const word = c.text.trim().slice(0, 64);
    if (!word) return;
    const next = chunks[i + 1]?.timestamp[0];
    let start = Math.max(0, Math.min(c.timestamp[0] ?? last, duration), last);
    let end = c.timestamp[1] ?? next ?? duration;
    end = Math.max(start, Math.min(end, duration));
    start = round(start);
    end = round(end);
    out.push({ word, start, end });
    last = start;
  });
  return out;
}

export function toText(words: Word[]): string {
  return words.map((w) => w.word).join(" ").replace(/\s+([,.!?;:])/g, "$1").trim();
}
