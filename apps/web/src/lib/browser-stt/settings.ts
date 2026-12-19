/** The learner's choice is kept in this browser only (localStorage). */
export const MODEL_ID = "onnx-community/whisper-base.en_timestamped";
export const MODEL_BASE = "/browser-ai/models/";
export const ORT_BASE = "/browser-ai/ort/";
const KEY = "tutorbot.browserTranscription";

export function browserTranscriptionOn(): boolean {
  try {
    return localStorage.getItem(KEY) === "on";
  } catch {
    return false;
  }
}

export function setBrowserTranscription(on: boolean): void {
  try {
    if (on) localStorage.setItem(KEY, "on");
    else localStorage.removeItem(KEY);
  } catch {
    /* private mode: the setting is not kept */
  }
}

/** True when this browser can run the model and `make browser-ai` has put its files on this computer. */
export async function browserTranscriptionReady(): Promise<boolean> {
  if (typeof WebAssembly === "undefined" || typeof Worker === "undefined") return false;
  try {
    const res = await fetch(`${MODEL_BASE}${MODEL_ID}/config.json`, { method: "HEAD", cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}
