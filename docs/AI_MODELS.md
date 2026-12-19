# AI models

The app works with **mock providers** by default (`*_PROVIDER=mock`). Every mock result says `provider: "mock"` and
the UI shows "Demo mode: AI not connected". `make ai-setup` (scripts/download-models.sh) downloads the models for the hardware tier and sets them in `.env`.
Local providers (`*_PROVIDER=local`) are in
`apps/api/app/ai/providers/local.py`. They are imported only when chosen, and fail with a clear message if the
package or service is missing. Install the Python packages with `cd apps/api && uv sync --group ai`.

Scores come from measurable signals only (SPEC 6.1). The LLM writes the feedback text and never sets a band.

| Capability | Default (local) | Licence | Size / RAM | Version locked |
|---|---|---|---|---|
| Speech-to-text | faster-whisper, model `small` (`WHISPER_MODEL=large-v3-turbo` on stronger computers) | MIT (code and weights) | ~500 MB (`small`, int8) | faster-whisper 1.2.1 |
| Voice activity | Silero VAD, built into faster-whisper (`vad_filter=True`) | MIT | small | bundled |
| Speech-to-text in the browser (optional) | transformers.js 4.3.2 + `onnx-community/whisper-base.en_timestamped` (encoder fp32, decoder q8), WebGPU or WASM. `make browser-ai`; turn on in Profile | Apache-2.0 (transformers.js), MIT (onnxruntime-web, Whisper weights) | ~160 MB, on the learner's device | transformers.js 4.3.2 |
| Pronunciation | Whisper word confidence as a proxy (see DECISIONS) | MIT | none extra | — |
| Fluency | word timings from speech-to-text (pauses, rate, fillers) | our code (MIT) | none | — |
| Grammar | LanguageTool server, HTTP (`erikvl87/languagetool:6.8`, `docker compose --profile ai`) | LGPL-2.1 (separate process) | ~1 GB RAM | image 6.8 |
| Key points covered | `MoritzLaurer/deberta-v3-base-zeroshot-v2.0` entailment model + clause embeddings | MIT | ~370 MB | — |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` | Apache-2.0 | ~90 MB | sentence-transformers 6.3.0 |
| LLM (feedback text) | Ollama `qwen3:4b` (`ollama/ollama:0.12.6`) | Apache-2.0 (Ollama MIT) | ~3 GB | image 0.12.6 |
| TTS (offline content only) | Kokoro-82M via `make audio` | Apache-2.0 | small | not run here |

**Check it yourself:** `make ai-check` scores a good and a poor answer for every speaking and writing type with
the real local models (recordings from the computer's voice) and asks the tutor two questions. Last run 2026-12-13
(Apple M5 Pro, 24 GB, macOS, `qwen3:8b`, Whisper `large-v3-turbo`): 10 types, 0 problems.

**Tested by hand on 2026-11-25 (Apple M5 Pro, 24 GB, macOS):** writing, speaking (all 7 types, WebM and MP4 recordings),
tutor and audio generation ran with real local models. Recordings came from a synthetic voice, not from learners.
On a Mac, run Ollama outside Docker (containers cannot use the GPU); `make start` starts it. Elsewhere you can use the
container with `OLLAMA_URL_DOCKER=http://ollama:11434` and `COMPOSE_PROFILES=ai`.
Not chosen by the LLM: bands. Its proofreading ideas are shown as "AI suggestion" and can be wrong.
Planned later: a wav2vec2 phoneme model for real pronunciation scoring (needs a licence check of the model card).
