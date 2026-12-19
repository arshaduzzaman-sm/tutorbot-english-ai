/// <reference lib="webworker" />
// Runs Whisper on the learner's device (SPEC 6.3). Model and runtime files come from this app's own server only.
import { env, pipeline, type AutomaticSpeechRecognitionPipeline } from "@huggingface/transformers";
import { MODEL_BASE, MODEL_ID, ORT_BASE } from "./settings";

env.allowRemoteModels = false;
env.allowLocalModels = true;
env.localModelPath = MODEL_BASE;
const ort = env.backends.onnx as { wasm?: { wasmPaths?: unknown; numThreads?: number } };
if (ort.wasm) {
  ort.wasm.wasmPaths = {
    mjs: `${ORT_BASE}ort-wasm-simd-threaded.asyncify.mjs`,
    wasm: `${ORT_BASE}ort-wasm-simd-threaded.asyncify.wasm`,
  };
  ort.wasm.numThreads = 1;
}

let asr: Promise<AutomaticSpeechRecognitionPipeline> | null = null;

async function load(): Promise<AutomaticSpeechRecognitionPipeline> {
  const gpu = "gpu" in navigator && !!(await (navigator as Navigator & { gpu: { requestAdapter(): Promise<unknown> } }).gpu.requestAdapter().catch(() => null));
  return (await pipeline("automatic-speech-recognition", MODEL_ID, {
    device: gpu ? "webgpu" : "wasm",
    dtype: { encoder_model: "fp32", decoder_model_merged: "q8" },
  })) as AutomaticSpeechRecognitionPipeline;
}

self.onmessage = async (e: MessageEvent<{ id: number; audio: Float32Array }>) => {
  const { id, audio } = e.data;
  try {
    asr ??= load();
    const out = await (await asr)(audio, { return_timestamps: "word", chunk_length_s: 30 });
    const one = Array.isArray(out) ? out[0] : out;
    self.postMessage({ id, text: one.text, chunks: one.chunks ?? [] });
  } catch (err) {
    asr = null;
    self.postMessage({ id, error: err instanceof Error ? err.message : String(err) });
  }
};
