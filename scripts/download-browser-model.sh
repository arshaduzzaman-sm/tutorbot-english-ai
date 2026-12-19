#!/usr/bin/env bash
# Optional in-browser transcription (SPEC 6.3): puts the Whisper model and the onnxruntime-web runtime in
# apps/web/public/browser-ai so the app serves them itself. The browser never downloads from another site.
#   make browser-ai            download (about 140 MB, once)
#   make browser-ai ARGS=--remove   delete the files again
set -euo pipefail
cd "$(dirname "$0")/.."

MODEL="onnx-community/whisper-base.en_timestamped"   # Whisper base.en (MIT licence), ONNX export with word timings
DEST="apps/web/public/browser-ai"
FILES=(config.json generation_config.json preprocessor_config.json tokenizer.json tokenizer_config.json
  added_tokens.json special_tokens_map.json normalizer.json vocab.json merges.txt
  onnx/encoder_model.onnx onnx/decoder_model_merged_quantized.onnx)

if [[ "${1:-}" == "--remove" ]]; then
  rm -rf "$DEST" && echo "Removed $DEST." && exit 0
fi

dir="$DEST/models/$MODEL"
mkdir -p "$dir/onnx" "$DEST/ort"
for f in "${FILES[@]}"; do
  if [[ -s "$dir/$f" ]]; then continue; fi
  echo "Downloading $f"
  curl -fsSL --retry 3 -o "$dir/$f.part" "https://huggingface.co/$MODEL/resolve/main/$f"
  mv "$dir/$f.part" "$dir/$f"
done

# The runtime comes from the installed npm package, so its version always matches the app's code.
ort="$(cd apps/web && node -e '
  const { createRequire } = require("module");
  const r = createRequire(require.resolve("@huggingface/transformers"));
  console.log(require("path").dirname(r.resolve("onnxruntime-web")));
')"
[[ -d "$ort" ]] || { echo "onnxruntime-web not found: run make setup (pnpm install) first." >&2; exit 1; }
cp "$ort"/ort-wasm-simd-threaded.asyncify.{mjs,wasm} "$DEST/ort/"

du -sh "$DEST" | awk '{print "In-browser transcription files ready: " $1 " in '"$DEST"'"}'
echo "Turn it on in the app: Profile > Transcribe on this device."
