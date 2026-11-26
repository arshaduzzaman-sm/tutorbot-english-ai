"""Question practice: auto-marking for objective tasks and attempt recording (SPEC 5A.3, Modules 7-8).

Marking here is our own simple practice method (share of correct parts). It is NOT official TOEFL scoring.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.services import review

# Task types: ETS TOEFL iBT 2026 (content/question_categories.json). Every objective item is worth 1 point at ETS.
LETTERS = {"complete_the_words"}  # type the missing second half of each word
SETS = {  # one text or recording with several single-answer questions
    "read_daily_life",
    "read_academic_passage",
    "listen_conversation",
    "listen_announcement",
    "listen_academic_talk",
}
SINGLE = {"listen_choose_response"}
ORDER = {"build_sentence"}
# Task types this module can mark. Writing and speaking need the AI evaluators.
AUTO_MARKED = LETTERS | SETS | SINGLE | ORDER
LISTENING = {"listen_choose_response", "listen_conversation", "listen_announcement", "listen_academic_talk"}
# Speaking tasks with a spoken prompt (the browser voice reads it; pre-generated audio replaces it later).
SPOKEN_PROMPT = {"listen_and_repeat", "take_an_interview"}
MODES = {"learn", "practice", "review", "timed_drill"}


@dataclass(frozen=True)
class Marking:
    score_ratio: float
    is_correct: bool
    correct_answer: dict[str, Any]
    parts: list[dict[str, Any]] = field(default_factory=list)


def _norm(v: Any) -> str:
    return " ".join(str(v).strip().split()).lower()


def mark_blanks(expected: dict[str, str], given: dict[str, str]) -> Marking:
    parts = [
        {"key": k, "correct": _norm(given.get(k, "")) == _norm(v), "expected": v, "given": given.get(k)}
        for k, v in sorted(expected.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else kv[0])
    ]
    right = sum(1 for p in parts if p["correct"])
    total = max(len(parts), 1)
    return Marking(right / total, right == len(parts), {"blanks": expected}, parts)


def mark_choices(correct: list[str], chosen: list[str], *, single: bool) -> Marking:
    """Single: right or wrong. Multiple: +1 per right choice, -1 per wrong choice, never below 0."""
    want, got = set(correct), set(chosen)
    if single:
        ok = len(got) == 1 and got == want
        return Marking(1.0 if ok else 0.0, ok, {"correct": sorted(want)})
    points = max(len(got & want) - len(got - want), 0)
    parts = [{"key": c, "correct": c in want, "selected": c in got} for c in sorted(want | got)]
    return Marking(points / max(len(want), 1), got == want, {"correct": sorted(want)}, parts)


def mark_order(expected: list[str], given: list[str]) -> Marking:
    """Build a Sentence: 1 point only for the exact order (ETS: 1 point per item). Parts show right neighbours."""
    want = {(a, b) for a, b in zip(expected, expected[1:], strict=False)}
    pairs = list(zip(given, given[1:], strict=False))
    parts = [{"key": f"{a}>{b}", "correct": (a, b) in want} for a, b in pairs]
    ok = list(given) == list(expected)
    return Marking(1.0 if ok else 0.0, ok, {"order": expected}, parts)


def mark_set(expected: dict[str, str], given: dict[str, str]) -> Marking:
    """A question set: 1 point per question; the ratio is the share answered correctly."""
    m = mark_blanks(expected, given)
    return Marking(m.score_ratio, m.is_correct, {"answers": expected}, m.parts)


def mark(category: str, answer: dict[str, Any], response: dict[str, Any]) -> Marking:
    if category not in AUTO_MARKED:
        raise AppError(422, "not_auto_marked", "This task type cannot be marked automatically.")
    try:
        if category in LETTERS:
            return mark_blanks(answer["blanks"], {str(k): str(v) for k, v in dict(response.get("blanks", {})).items()})
        if category in SETS:
            return mark_set(answer["answers"], {str(k): str(v) for k, v in dict(response.get("answers", {})).items()})
        if category in SINGLE:
            return mark_choices(answer["correct"], [str(c) for c in list(response.get("selected", []))], single=True)
        return mark_order(answer["order"], [str(p) for p in list(response.get("order", []))])
    except (TypeError, ValueError, AttributeError) as exc:
        raise AppError(422, "bad_response", "The answer is not in the expected shape.") from exc


def public_content(category: str, content: dict[str, Any]) -> dict[str, Any]:
    """Content learners may see before answering. The audio script never goes in the page (it can hold the answer)."""
    allowed = {
        "text",
        "prefixes",
        "passage",
        "questions",
        "points",
        "posts",
        "professor",
        "scenario",
        "question",
        "paragraphs",
        "image",
        "prompt",
        "speakers",
    }
    return {k: v for k, v in content.items() if k in allowed}


async def answer_question(
    session: AsyncSession,
    user_id: str,
    question_id: uuid.UUID,
    response: dict[str, Any],
    mode: str,
    duration_seconds: int | None,
) -> dict[str, Any]:
    if mode not in MODES:
        raise AppError(422, "bad_mode", "Mode must be learn, practice or review.")
    row = (
        (
            await session.execute(
                text(
                    "select q.id, q.category_id, c.code, q.answer, q.explanation from public.questions q "
                    "join public.question_categories c on c.id = q.category_id "
                    "where q.id = :id and q.status = 'published' and q.deleted_at is null"
                ),
                {"id": question_id},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AppError(404, "question_not_found", "Question not found.")
    m = mark(row["code"], dict(row["answer"]), response)
    await session.execute(
        text(
            "insert into public.attempts "
            "(user_id, question_id, category_id, mode, is_correct, score_ratio, duration_seconds) "
            "values (:u, :q, :c, cast(:m as public.practice_mode), :ok, :s, :d)"
        ),
        {
            "u": user_id,
            "q": row["id"],
            "c": row["category_id"],
            "m": mode,
            "ok": m.is_correct,
            "s": round(m.score_ratio, 4),
            "d": duration_seconds,
        },
    )
    notebook = await review.record(session, user_id, row["id"], m.score_ratio, m.is_correct, datetime.now(UTC))
    return {
        "notebook": notebook,
        "score_ratio": m.score_ratio,
        "is_correct": m.is_correct,
        "correct_answer": m.correct_answer,
        "parts": m.parts,
        "explanation": row["explanation"],
        "note": "Practice marking: our own simple method, not an official TOEFL score.",
    }


async def speech(session: AsyncSession, question_id: uuid.UUID) -> dict[str, Any]:
    """What the audio says, for the browser's speech voice and the Learn-mode transcript.

    A conversation is a list of turns: one part per turn.
    """
    row = (
        (
            await session.execute(
                text(
                    "select q.external_id, c.code, q.content from public.questions q "
                    "join public.question_categories c on c.id = q.category_id "
                    "where q.id = :id and q.status = 'published' and q.deleted_at is null"
                ),
                {"id": question_id},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None or row["code"] not in LISTENING | SPOKEN_PROMPT:
        raise AppError(404, "audio_not_found", "This question has no audio.")
    content = dict(row["content"])
    raw = content.get("audio_script")
    if isinstance(raw, list):  # a discussion: one part per speaker turn
        turns = [t for t in raw if isinstance(t, dict)]
        return {
            "external_id": row["external_id"],
            "parts": [str(t.get("text", "")) for t in turns],
            "transcript": "\n".join(f"{t.get('speaker', '')}: {t.get('text', '')}" for t in turns),
        }
    if not raw:
        raise AppError(404, "audio_not_found", "This question has no audio.")
    script = str(raw)
    return {"external_id": row["external_id"], "parts": [script], "transcript": script}
