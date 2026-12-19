# Content guide

1. **Original only.** Never copy Pearson, textbook or website questions. Write your own topics and sentences.
2. Every question has: `external_id`, `category` (one of 22 codes), `difficulty`, `instructions`, `content`,
   `answer`, `explanation`, `learning_objective`, `scoring_criteria`, `key_points`; options need `is_correct`.
   Source/licence/author default to original / CC-BY-SA-4.0 / TutorBot English AI contributors.
3. Lessons follow **Learn → See → Try → Check → Review**, in short sentences and common words.
4. Status: `draft`, `ai_generated`, `reviewed`, `published`. AI-generated items stay `ai_generated` until a
   `content_editor` approves them. Learners only see `published` (enforced by RLS).
5. **Instructions** are short, in our own words, and give **no timings or word limits**. Those come only
   from the verified exam blueprint (M4), never from memory.
6. **Importing:** `make import FILE=my-questions.csv` (or `.json`) checks every question with the same rules
   as the seed builder (`scripts/content_rules.py`) and merges it into `content/questions/imported.json`.
   New questions are `draft` unless you pass `STATUS=...`. See the header of `scripts/import_content.py`
   for the CSV columns. Review the Git diff, then run `make seed`.
7. After editing `content/`, run `make seed` (validates and regenerates `supabase/seed.sql`), then
   `make content` to load the questions into the running app without losing data (`make update` does this too).
   It adds new questions and updates questions that staff never edited in the admin area (version 1); edited
   questions and every question's status are left alone. CI fails if seed.sql is out of date.
8. Audio is generated offline with `make audio` (Kokoro). Questions keep the text to speak in `audio_script`.
9. Scoring criteria names must match the trait names printed on Pearson's test-format pages (checked 2026-11-22). Where a page names none (most reading and listening choice tasks, Answer Short Question: "scored as either correct or incorrect"), leave `scoring_criteria` empty.
10. **Vocabulary** (`content/vocabulary/level-N.json`): sets of about 26 words. Each word has `id`
    (`word-partofspeech`), `word`, `part_of_speech`, `meaning` (simple words) and `example` (one short
    original sentence). Word choice follows frequency (see `content/LICENSE.md`); never copy dictionary definitions.
11. **Pronunciation** (`content/pronunciation.json`): each topic has a `tip` in our own words, `examples` and at
    least 5 `drill` items. `listen_choose` items say one word (`say`) and offer real minimal pairs; `choose`
    items have a `prompt` and an `explanation`. Answers and `say` never reach the page.
12. **Question banks**: `content/questions/*_bank.json` hold 28 original topics; each topic supplies one
    question of every auto-marked reading and listening type, so some passages appear in more than one type.
13. **Key points** (speaking and writing content checks) are short **statements of facts the answer should
    contain**, in the words of the model answer: "the start date is during my final exams", not "explain the clash"
    or "be polite". The entailment model checks facts, so instructions-style points are never matched and learners
    would be told they "missed" them. `make ai-check ARGS=--all` fails if a model answer does not cover all its
    key points or an unrelated answer is not marked down.
14. **Word limits in model answers** follow the task: Summarize Written Text one sentence of 5-75 words,
    Summarize Spoken Text 50-70 words, Write Essay 200-300 words.
15. `content/questions/speaking_writing_extra.json` (2026-12-19) brings every speaking and writing type to 30
    questions (SPEC 11, M3).
