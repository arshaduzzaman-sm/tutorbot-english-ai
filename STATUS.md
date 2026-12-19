# STATUS

**Current milestone:** PTE restore on `pte-restore` (TOEFL migration reverted 2026-12-13, see DECISIONS) · **Last updated:** 2026-12-19
Earlier milestones: docs/HISTORY.md. M3/M4 acceptance: PR #14. M3 content target (30 per speaking/writing type) was
missed there (4-16 each) and met on 2026-12-19: 214 new original questions, loaded with `make content`.

## M5 acceptance (AI personalisation)
- [x] Recommendations change with real attempt history (API test with seeded users; e2e progress page)
- [x] Adaptive difficulty: weak run → easier questions, strong run → harder (API test)
- [x] Readiness as bands only, weekly check-in, daily plan from recommendations (unit + e2e)
- [x] Tutor adapts to level, stays on topic, refuses score promises, daily limit (API + e2e)
- [x] Optional in-browser transcription (SPEC 6.3): transformers.js Whisper base.en in the browser, files served by the
  app (`make browser-ai`); only text + timings sent; falls back to the server (API test + e2e with real speech)

## M6 acceptance (analytics)
- [x] Charts from real data with data-table alternatives, correct against seeded data (API test + e2e + axe)
- [x] By question type with last-14-days comparison, weekly skill trend, CSV report export

## M7 acceptance (administration)
- [x] Only admin/content_editor reach admin features: every route tested for 401/403; pages return 404
- [x] AI-generated content cannot be published without approval by a different staff member (API test, database
  trigger test with direct SQL, e2e)
- [x] Content review workflow with versions, uploads, learner reports, users and roles, blueprints, usage, calibration

## M8 acceptance (release)
- [x] OWASP Top 10 review (docs/SECURITY_REVIEW.md); CSP added; licence audit (docs/LICENCE_AUDIT.md)
- [x] Secret scan of the full history (`scripts/secret_scan.py`, also in CI): none found
- [x] `make backup` / `make restore` (round trip tested: accounts, progress, content and recordings match)
- [x] README, release notes (docs/releases/v1.0.0.md), licence files
- [x] macOS fresh clone (2026-12-15): `make setup` → `make start` → e2e 38 passed (register, lesson, speaking, mini mock);
  `make ai-setup` → `make start` → `make ai-check` 0 problems, offline. · [ ] Windows, Linux: documented, not tested
- [ ] GitHub release `v1.0.0`: after the owner merges to `main`
- [x] Docker images rebuilt from `pte-restore` on 2026-12-13; in the container: local AI, Ollama and LanguageTool reachable

## Test results (2026-12-19, local, `pte-restore`)
- Backend `pytest -q`: 134 passed · Frontend `vitest`: 32 passed · E2E (desktop + 375 px, `make dev`, mock AI): 39 passed
- In-browser transcription e2e also passes against the rebuilt Docker app with local AI
- Earlier (2026-11-22): backend 121 passed · `ruff`, `ruff format`, `mypy --strict`: clean
- Frontend `vitest`: 30 passed · `tsc`, `eslint`, `next build`: clean · E2E Playwright (desktop + 375 px): 37 passed
- `pnpm audit --prod`, `pip-audit`: no known vulnerabilities · `build_seed.py --check`: up to date

## Content counts
- Lessons: 95 in 21 units (6 levels) · Placement items: 18 · Academy pages: 22 · Blueprints: 6
- Practice questions: 660, at least 30 for every one of the 22 task types (speaking/writing reached 30 on 2026-12-19) · Vocabulary: 1,561 words in 61 sets · Pronunciation: 25 topics, 146 drill items

## Next step
1. Owner: review and merge PR #17 (`pte-restore` → `main`).
2. Owner (or agent when asked): tag `v1.0.0` on `main` and publish the release with docs/releases/v1.0.0.md.

## Unverified rules (marked `verified: false`; Pearson does not publish these)
- Item counts per task in a full test (full_mock: 72 items) and the order of items inside a section.
- Section clocks we chose: Reading 30 min, Listening 23 min after Summarize Spoken Text, mini/section mock clocks.
- Read Aloud answer time 40 s (our choice) · timed-drill time per item: 120 s reading, 90 s listening (our rule).
- Official CEFR-to-PTE table: none published, so the app shows CEFR levels only.

## Known limitations
- CI uses mock AI. Real local AI: `make ai-setup` then `make ai-check` (10 types + tutor, 0 problems on 2026-12-19, macOS) and
  `make ai-check ARGS=--all` (content scoring of all 300 speaking/writing questions: 0 problems); not in CI.
- Grammar bands come from LanguageTool, which misses some errors; the LLM adds unscored suggestions.
- Pronunciation uses Whisper word confidence as a proxy, not a phoneme model.
- No 10-90 estimates. The calibration tool sets the minimum (30 ratings per type, 60% exact, 80% adjacent); turning
  them on is a separate decision.
- Tutor topic filter is a keyword check; unusual on-topic questions may get the "English and PTE only" reply.
- Admin uploads accept JSON (CSV via `make import`). Uploaded questions live in the database; export them with
  `GET /api/v1/admin/questions/export` and commit them to `content/` to keep them after `make reset`.
- Listening audio: Kokoro files made (2,234, `make audio --dry-run`: none missing on 2026-12-19); they are git-ignored,
  so a fresh clone runs `make audio` or uses the browser voice.
- Legal: get advice on descriptive use of "PTE" (docs/LEGAL_NOTES.md); privacy/terms pages need a lawyer.
- `make` needs a Unix shell; Windows users use WSL2 or `scripts/setup.ps1`.
