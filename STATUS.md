# STATUS

**Current milestone:** M5-M8 done on `m5-m8` (PR 3 of 3): v1.0.0 ready once merged · **Last updated:** 2026-11-26 (TOEFL iBT migration)
Earlier milestones: docs/HISTORY.md. M3/M4 acceptance: PR #14.

## M5 acceptance (AI personalisation)
- [x] Recommendations change with real attempt history (API test with seeded users; e2e progress page)
- [x] Adaptive difficulty: weak run → easier questions, strong run → harder (API test)
- [x] Readiness as bands only, weekly check-in, daily plan from recommendations (unit + e2e)
- [x] Tutor adapts to level, stays on topic, refuses score promises, daily limit (API + e2e)
- [ ] Optional in-browser transcription: not built. The browser Web Speech API sends audio to a cloud service in
  most browsers (breaks local-only), and in-browser Whisper needs model files we could not download here.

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
- [ ] Windows and macOS: documented, not tested · [ ] GitHub release `v1.0.0`: after the owner merges to `main`
- [ ] Docker image rebuild not re-run here (this sandbox's proxy certificate is not trusted inside Docker builds)

## TOEFL iBT migration (2026-11-26, branch `toefl-migration`)
The owner changed the target exam from PTE Academic to **TOEFL iBT (2026 ETS format)**. PTE was removed.
- 12 ETS task types in 4 sections (Reading, Listening, Writing, Speaking); migration `20261126000001_toefl_ibt.sql`
  (`exam_section` enum, target = TOEFL band 1-6 in half steps). Facts: `content/blueprints/task_rules.json` (ETS PDF).
- New auto-marking (Complete the Words letters, question sets, Build a Sentence), evaluators for Write an Email,
  Academic Discussion, Listen and Repeat, Take an Interview. ETS disclaimer everywhere.

## Test results (2026-11-26, local)
- Backend `pytest -q`: 126 passed · `ruff`, `mypy --strict`: clean
- Frontend `vitest`: 31 passed · `tsc`, `eslint`, `next build`: clean
- E2E Playwright (desktop + 375 px): 37 passed (33 with real local AI; the 4 demo-mode checks passed with mock AI)

## Content counts
- Lessons: 95 in 21 units (6 levels) · Placement items: 18 · Academy pages: 12 · Blueprints: 7
- Practice questions: 144 (Reading 24, Listening 55, Writing 32, Speaking 33) · Vocabulary: 1,561 words · Pronunciation: 25 topics

## Next step
1. Owner: review and merge `toefl-migration`.
2. Write more TOEFL questions (target: 30+ per task type), then run `make audio` for real listening voices.
3. Optional: two-stage adaptive Reading/Listening tests like ETS (router + lower/upper module).

## Unverified rules (marked `verified: false`; ETS does not publish these)
- Listen and Repeat answer time: 12 s in practice (our choice), 20 s max upload.
- Word guides: Write an Email 80-150, Academic Discussion 100-200 (soft guide only; ETS gives time only).
- Writing section clock of 6 min for Build a Sentence in our tests; mini/section test clocks.
- Our practice tests are linear; ETS Reading and Listening are two-stage adaptive.
- Item counts per task in our tests are limited by our question sets (full_mock: 61 items).
- Exam-mode 3-second silence stop for Listen and Repeat · timed-drill time per item.
- No official CEFR-to-band table is used for estimates; the app shows CEFR levels and criterion bands only.

## Known limitations
- CI uses mock AI. Real local AI was checked on macOS (docs/AI_MODELS.md), not by automated tests.
- Grammar bands come from LanguageTool, which misses some errors; the LLM adds unscored suggestions.
- Pronunciation uses Whisper word confidence as a proxy, not a phoneme model.
- No 1-6 band or 0-120 estimates. Turning them on needs calibration (30 ratings per type) and a separate decision.
- Tutor topic filter is a keyword check; unusual on-topic questions may get the "English and TOEFL iBT only" reply.
- Admin uploads accept JSON (CSV via `make import`); export uploaded questions to keep them after `make reset`.
- Streak and "today" use UTC days. Recordings have no automatic expiry yet.
- Listening audio: `make audio` (Kokoro) not run; the browser voice is used without the files.
- Legal: get advice on descriptive use of "TOEFL iBT" (docs/LEGAL_NOTES.md); privacy/terms pages need a lawyer.
- `make` needs a Unix shell; Windows users use WSL2 or `scripts/setup.ps1`.
