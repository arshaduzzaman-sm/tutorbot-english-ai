# TutorBot English AI: one-command local setup (SPEC 3.4). Run `make help`.
SHELL := /bin/bash
# Services not needed by the app are skipped to save memory on 8 GB computers.
SUPABASE_EXCLUDE := studio,imgproxy,edge-runtime,logflare,vector,supavisor,realtime,postgres-meta
API := apps/api
# Read from .env when it is there; change it if another program already uses 8000.
API_PORT = $(or $(shell sed -n 's/^API_PORT=//p' .env 2>/dev/null),8000)
# local (default): no login, the app signs this computer's learner in. accounts: email registration and login.
AUTH_MODE ?= $(or $(shell sed -n 's/^AUTH_MODE=//p' .env 2>/dev/null),local)
# `uv run` removes packages that are not in the default groups, which used to uninstall the AI packages after
# `make ai-setup`. --inexact keeps them; with INSTALL_AI=1 the dev server also installs them if missing.
UV_RUN = uv run --inexact
UV_DEV = uv run $(if $(filter 1,$(shell sed -n 's/^INSTALL_AI=//p' .env 2>/dev/null)),--group ai,--inexact)
# Speech and text models live in models/huggingface (the API container uses the same folder).
HF := HF_HOME="$(CURDIR)/models/huggingface" HF_HUB_OFFLINE="$(or $(shell sed -n 's/^HF_HUB_OFFLINE=//p' .env 2>/dev/null),0)"

.PHONY: help setup start stop dev ai-setup browser-ai ai-check dev-api dev-web test test-api test-web test-e2e lint typecheck codegen seed content import admin backup restore audio reset update mock status

help: ## Show all commands
	@grep -E '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'

setup: ## Check tools, install, start Supabase, migrate + seed, write .env files
	@scripts/setup.sh

start: ## Start everything (Supabase + API + web) at http://localhost:3000
	supabase start -x $(SUPABASE_EXCLUDE)
	@scripts/write-env.sh >/dev/null
	@mkdir -p recordings models apps/web/public/audio apps/web/public/browser-ai
	@scripts/start-ollama.sh
	APP_UID="$(shell id -u)" APP_GID="$(shell id -g)" docker compose up -d --build
	@echo "App: http://localhost:3000   API: http://localhost:$(API_PORT)/docs   Email viewer: http://127.0.0.1:54324"

stop: ## Stop everything (your data is kept)
	-docker compose down
	supabase stop

mock: ## Start with mock AI only (for low-power computers). Same as start in M1.
	@sed -i.bak -E 's/^(STT|PRONUNCIATION|FLUENCY|TTS|GRAMMAR|EMBEDDER|LLM)_PROVIDER=.*/\1_PROVIDER=mock/' .env && rm -f .env.bak
	$(MAKE) start

dev: ## Developer mode: Supabase + API and web with hot reload (no Docker build)
	supabase start -x $(SUPABASE_EXCLUDE)
	@scripts/write-env.sh >/dev/null
	@trap 'kill 0' EXIT; (cd $(API) && $(HF) $(UV_DEV) uvicorn app.main:app --reload --host 127.0.0.1 --port $(API_PORT)) & NEXT_PUBLIC_API_URL="http://localhost:$(API_PORT)" API_URL_INTERNAL="http://127.0.0.1:$(API_PORT)" AUTH_MODE="$(AUTH_MODE)" pnpm --filter web dev

test: test-api test-web test-e2e ## Run all tests (needs Supabase running for API + e2e)

test-api: ## Backend tests (unit + integration)
	cd $(API) && REQUIRE_DB=1 $(UV_RUN) pytest -q

test-web: ## Frontend unit tests
	pnpm --filter web test --silent

test-e2e: ## End-to-end tests (the app must be running: make start or make dev)
	pnpm --filter e2e test

ai-setup: ## Turn on real local AI: download models for this computer and switch .env to local providers
	@scripts/download-models.sh

browser-ai: ## Optional: speech model for in-browser transcription (about 140 MB; ARGS=--remove deletes it)
	@scripts/download-browser-model.sh $(ARGS)

ai-check: ## Check the real local AI end to end (needs local providers in .env, Ollama and LanguageTool)
	cd $(API) && $(HF) uv run --group ai python ../../scripts/ai_check.py $(ARGS)

lint: ## Lint backend and frontend
	cd $(API) && $(UV_RUN) ruff check . && $(UV_RUN) ruff format --check .
	pnpm --filter web lint

typecheck: ## Type-check backend and frontend
	cd $(API) && $(UV_RUN) mypy app
	pnpm --filter web typecheck

codegen: ## Regenerate GraphQL + OpenAPI types for the frontend
	cd $(API) && $(UV_RUN) python -m app.export_contracts ../web/src
	pnpm --filter web codegen

seed: ## Rebuild supabase/seed.sql from content/
	python3 scripts/build_seed.py

content: ## Add new practice questions from content/ to the running app (keeps your data)
	@scripts/load_content.sh

import: ## Check and import questions: make import FILE=path/to/file.csv [STATUS=draft]
	python3 scripts/import_content.py $(FILE) $(if $(STATUS),--status $(STATUS),)

admin: ## Give a registered account a staff role: make admin EMAIL=you@example.com [ROLE=content_editor]
	bash scripts/grant-role.sh $(EMAIL) $(or $(ROLE),admin)

backup: ## Back up all local data (accounts, progress, content, recordings) to backups/
	bash scripts/backup.sh

restore: ## Restore a backup (REPLACES current data): make restore DIR=backups/<date>
	bash scripts/restore.sh $(DIR)

audio: ## Pre-generate listening audio with Kokoro (optional; browser voice is the fallback)
	python3 scripts/generate_audio.py

reset: ## DELETE all local data and start fresh (asks first)
	@read -r -p "This deletes ALL local accounts, progress and recordings. Type 'yes' to continue: " ans; \
	if [ "$$ans" = "yes" ]; then supabase db reset && python3 scripts/local_learner.py; echo "All local data was reset."; else echo "Cancelled."; fi

update: ## Get the latest version and apply new migrations (keeps your data)
	git pull --ff-only
	pnpm install --frozen-lockfile
	cd $(API) && uv sync --frozen
	supabase migration up
	@scripts/load_content.sh
	docker compose up -d --build

status: ## Show local service URLs
	supabase status
	docker compose ps
