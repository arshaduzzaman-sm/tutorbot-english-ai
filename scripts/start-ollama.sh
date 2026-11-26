#!/usr/bin/env bash
# Starts Ollama on this computer when .env asks for the local LLM and it is installed but not running.
# Not needed when Ollama runs in Docker (OLLAMA_URL_DOCKER=http://ollama:11434).
set -euo pipefail
cd "$(dirname "$0")/.."
grep -q '^LLM_PROVIDER=local' .env 2>/dev/null || exit 0
grep -q '^OLLAMA_URL_DOCKER=http://ollama:' .env && exit 0
url=http://127.0.0.1:11434/api/version
curl -fs -o /dev/null --max-time 2 "$url" && exit 0
command -v ollama >/dev/null 2>&1 || { echo "Ollama is not installed: https://ollama.com/download (tutor and feedback text need it)"; exit 0; }
mkdir -p models
OLLAMA_HOST=127.0.0.1:11434 nohup ollama serve > models/ollama.log 2>&1 &
for _ in $(seq 1 20); do curl -fs -o /dev/null --max-time 1 "$url" && { echo "Ollama started."; exit 0; }; sleep 0.5; done
echo "Ollama did not start. See models/ollama.log"
