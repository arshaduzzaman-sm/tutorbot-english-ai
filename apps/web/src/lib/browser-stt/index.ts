"use client";

import { type Chunk, toText, toWords, type Word } from "./words";

export { browserTranscriptionOn, browserTranscriptionReady, setBrowserTranscription } from "./settings";

let worker: Worker | null = null;
let seq = 0;

/** Decodes the recording to 16 kHz mono on this device. The audio never leaves the browser in this mode. */
async function pcm16k(blob: Blob): Promise<Float32Array> {
  const ctx = new AudioContext({ sampleRate: 16000 });
  try {
    const buf = await ctx.decodeAudioData(await blob.arrayBuffer());
    return buf.getChannelData(0).slice();
  } finally {
    void ctx.close();
  }
}

export async function transcribeInBrowser(blob: Blob, seconds: number): Promise<{ text: string; words: Word[] }> {
  const audio = await pcm16k(blob);
  worker ??= new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  const w = worker;
  const id = ++seq;
  type Reply = { id: number; text?: string; chunks?: Chunk[]; error?: string };
  const reply = await new Promise<Reply>((resolve) => {
    const on = (e: MessageEvent<Reply>) => {
      if (e.data.id !== id) return;
      w.removeEventListener("message", on);
      resolve(e.data);
    };
    w.addEventListener("message", on);
    w.postMessage({ id, audio }, [audio.buffer]);
  });
  if (reply.error !== undefined) throw new Error(reply.error);
  const words = toWords(reply.chunks ?? [], Math.max(seconds, audio.length / 16000));
  return { text: words.length ? toText(words) : (reply.text ?? "").trim(), words };
}
