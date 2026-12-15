#!/usr/bin/env bash
# Turns on the real local AI (`make ai-setup`): downloads the models for this computer's hardware tier and
# switches .env from mock to local providers. Everything stays on this computer (SPEC 3.2, 6).
#
#   scripts/download-models.sh            # tier from scripts/detect-hardware.sh
#   scripts/download-models.sh minimum    # or: recommended | minimum
#   scripts/download-models.sh --plan     # only print the tier and what would be downloaded
#
# recommended (16 GB RAM+): Whisper large-v3-turbo (~1.6 GB) + qwen3:8b (~5.2 GB)
# minimum     (8 GB RAM+):  Whisper small (~0.5 GB) + qwen3:4b (~2.6 GB)
# Both: embeddings all-MiniLM-L6-v2 (~90 MB), entailment deberta-v3-base-zeroshot-v2.0 (~370 MB), LanguageTool image.
# Models go to models/ (git-ignored): models/huggingface for speech and text models, Ollama keeps its own store.
set -euo pipefail
cd "$(dirname "$0")/.."

plan_only=0
tier=""
for arg in "$@"; do
  case "$arg" in
    --plan) plan_only=1 ;;
    recommended|minimum) tier="$arg" ;;
    *) echo "Unknown option: $arg (use recommended, minimum or --plan)"; exit 2 ;;
  esac
done
[ -n "$tier" ] || tier="$(scripts/detect-hardware.sh)"
mkdir -p models/huggingface
echo "$tier" > models/.tier

case "$tier" in
  recommended) llm=qwen3:8b; whisper=large-v3-turbo; size="about 7.5 GB" ;;
  minimum)     llm=qwen3:4b; whisper=small;          size="about 3.5 GB" ;;
  *)
    echo "Hardware tier: mock (less than 8 GB RAM). The app runs with mock AI (Demo mode); no models needed."
    exit 0 ;;
esac
echo "Hardware tier: $tier: Whisper $whisper, LLM $llm, embeddings and entailment models ($size download)."
if [ "$plan_only" = 1 ]; then
  echo "Real AI is off until you run: make ai-setup"
  exit 0
fi

[ -f .env ] || { echo "No .env yet. Run make setup first."; exit 1; }

# Sets KEY=value in .env, replacing the line if it exists.
set_env() {
  if grep -q "^$1=" .env; then
    sed -i.bak -E "s#^$1=.*#$1=$2#" .env && rm -f .env.bak
  else
    printf '%s=%s\n' "$1" "$2" >> .env
  fi
}

echo "== 1/4 Python packages for speech and text models =="
(cd apps/api && uv sync --group ai)

echo "== 2/4 Speech and text models (into models/huggingface) =="
(cd apps/api && HF_HOME="$PWD/../../models/huggingface" uv run --group ai python - "$whisper" <<'PY'
import sys

from faster_whisper import WhisperModel
from sentence_transformers import CrossEncoder, SentenceTransformer

from app.core.config import get_settings

s = get_settings()
WhisperModel(sys.argv[1], device="cpu", compute_type="int8")
SentenceTransformer(s.embedding_model)
CrossEncoder(s.entailment_model, max_length=512)
print("Speech, embedding and entailment models are ready.")
PY
)

echo "== 3/4 Language model ($llm) =="
if command -v ollama >/dev/null 2>&1; then
  # Ollama on this computer (on a Mac only this copy can use the GPU); the API container reaches it through Docker.
  set_env LLM_PROVIDER local  # so start-ollama.sh starts it
  scripts/start-ollama.sh
  ollama pull "$llm"
  set_env OLLAMA_URL_DOCKER http://host.docker.internal:11434
  set_env COMPOSE_PROFILES grammar
else
  echo "Ollama is not installed on this computer, so the Ollama container is used (CPU only)."
  echo "For a faster tutor on a Mac or with a GPU, install it from https://ollama.com/download and run make ai-setup again."
  docker compose --profile ai up -d ollama
  for _ in $(seq 1 30); do docker compose exec -T ollama ollama list >/dev/null 2>&1 && break; sleep 1; done
  docker compose exec -T ollama ollama pull "$llm"
  set_env OLLAMA_URL_DOCKER http://ollama:11434
  set_env COMPOSE_PROFILES ai
fi

echo "== 4/4 Grammar checker (LanguageTool) and .env =="
docker compose --profile grammar up -d languagetool
for p in STT PRONUNCIATION FLUENCY TTS GRAMMAR EMBEDDER LLM; do set_env "${p}_PROVIDER" local; done
set_env LLM_MODEL "$llm"
set_env WHISPER_MODEL "$whisper"
set_env INSTALL_AI 1
# The models are on disk now: never contact the Hugging Face Hub at run time (local only, SPEC 3.2).
set_env HF_HUB_OFFLINE 1

echo
echo "Real AI is on. Next: make start (rebuilds the API with the AI packages), then make ai-check to test it."
echo "To go back to Demo mode: make mock."
