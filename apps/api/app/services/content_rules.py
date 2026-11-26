"""Shared content checks for practice questions (used by build_seed.py and import_content.py).

Each check returns a list of plain-English problems; an empty list means the question is valid.
"""

from __future__ import annotations

import re
from typing import Any

DIFFICULTIES = {"beginner", "intermediate", "advanced"}
STATUSES = {"draft", "ai_generated", "reviewed", "published"}
REQUIRED = ("external_id", "category", "difficulty", "instructions", "explanation", "learning_objective")
GAP = re.compile(r"\{\{(\d+)\}\}")

LETTER_TYPES = {"complete_the_words"}
SET_TYPES = {
    "read_daily_life",
    "read_academic_passage",
    "listen_conversation",
    "listen_announcement",
    "listen_academic_talk",
}
CHOICE_TYPES = {"listen_choose_response"}
AUDIO_TYPES = {
    "listen_choose_response",
    "listen_conversation",
    "listen_announcement",
    "listen_academic_talk",
    "listen_and_repeat",
    "take_an_interview",
}
WRITING_TYPES = {"write_email", "academic_discussion"}


def _letters(content: dict[str, Any], answer: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    gaps = GAP.findall(str(content.get("text", "")))
    want = answer.get("blanks", {})
    prefixes = content.get("prefixes", {})
    if not gaps:
        errs.append("text has no {{n}} gaps")
    if sorted(gaps) != sorted(want) or sorted(gaps) != sorted(prefixes):
        errs.append("gaps, content.prefixes and answer.blanks must have the same keys")
    for k, v in want.items():
        if not str(v).isalpha() or not str(prefixes.get(k, "")).isalpha():
            errs.append(f"gap {k}: prefix and missing letters must be letters only")
    return errs


def _set(content: dict[str, Any], answer: dict[str, Any], cat: str) -> list[str]:
    errs: list[str] = []
    qs = content.get("questions", [])
    want = answer.get("answers", {})
    if cat.startswith("read_") and not content.get("passage"):
        errs.append("reading set needs content.passage")
    if not 2 <= len(qs) <= 5:
        errs.append("a set needs 2 to 5 questions")
    keys = [str(x.get("key")) for x in qs]
    if sorted(keys) != sorted(want):
        errs.append("question keys do not match answer.answers")
    for x in qs:
        labels = [o.get("label") for o in x.get("options", [])]
        if len(labels) < 3 or len(set(labels)) != len(labels) or not x.get("question"):
            errs.append(f"question {x.get('key')}: needs text and at least 3 options with unique labels")
        elif want.get(str(x.get("key"))) not in labels:
            errs.append(f"question {x.get('key')}: answer is not one of its options")
        if any("is_correct" in o for o in x.get("options", [])):
            errs.append(f"question {x.get('key')}: put the answer in answer.answers, not in the options")
    return errs


def check_question(item: dict[str, Any], categories: set[str]) -> list[str]:
    """All problems with one question, prefixed by its id."""
    ext = item.get("external_id", "<no id>")
    errs = [f"missing {f}" for f in REQUIRED if not item.get(f)]
    if errs:
        return [f"{ext}: {e}" for e in errs]
    cat = item["category"]
    content, answer, options = item.get("content", {}), item.get("answer", {}), item.get("options", [])
    if cat not in categories:
        errs.append(f"unknown category {cat}")
    if item["difficulty"] not in DIFFICULTIES:
        errs.append(f"bad difficulty {item['difficulty']!r}")
    if item.get("status", "published") not in STATUSES:
        errs.append(f"bad status {item.get('status')!r}")
    if cat in AUDIO_TYPES and not content.get("audio_script"):
        errs.append("listening question needs content.audio_script")
    if cat in CHOICE_TYPES:
        labels = [o.get("label") for o in options]
        correct = sorted(o["label"] for o in options if o.get("is_correct"))
        if len(options) < 3 or len(set(labels)) != len(labels):
            errs.append("needs at least 3 options with unique labels")
        if correct != sorted(answer.get("correct", [])):
            errs.append("answer.correct does not match the options marked is_correct")
        if len(correct) != 1:
            errs.append("single-answer question needs exactly one correct option")
    if cat in LETTER_TYPES:
        errs += _letters(content, answer)
    if cat in SET_TYPES:
        errs += _set(content, answer, cat)
    if cat == "build_sentence":
        ids = [p.get("id") for p in content.get("paragraphs", [])]
        order = answer.get("order", [])
        if not content.get("prompt"):
            errs.append("build_sentence needs content.prompt (what the other person says)")
        if len(ids) < 4 or sorted(ids) != sorted(order):
            errs.append("answer.order must list every word chunk id (at least 4)")
        elif ids == order:
            errs.append("word chunks are already in the right order; shuffle them")
    if cat == "listen_and_repeat" and answer.get("reference_text") != content.get("audio_script"):
        errs.append("answer.reference_text must equal the audio_script")
    if cat in WRITING_TYPES and not content.get("prompt"):
        errs.append("writing task needs content.prompt")
    if cat == "academic_discussion" and len(content.get("posts", [])) != 2:
        errs.append("academic_discussion needs two student posts in content.posts")
    return [f"{ext}: {e}" for e in errs]
