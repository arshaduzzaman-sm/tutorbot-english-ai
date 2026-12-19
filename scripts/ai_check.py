"""Checks the real local AI end to end (SPEC 6, 7). Run with `make ai-check`.

For every speaking and writing task type it scores one good answer (the question's own model answer or reference
text) and one poor answer with the configured providers, and checks that:
- every provider is "local" (no mock fallback),
- the good answer gets better bands than the poor one,
- the LLM wrote feedback without a number score or a score promise.
Speaking answers are spoken by the computer's own voice (macOS `say`, or `espeak-ng` on Linux), so this is a smoke
test of the pipeline, not a measure of accuracy on learners' voices. It also asks the tutor two questions.

Needs: `uv sync --group ai`, Ollama with LLM_MODEL pulled, and LanguageTool (`docker compose --profile ai up -d`).

`make ai-check ARGS=--all` also checks the content scoring of EVERY speaking and writing question in content/: its
own model answer must get the strongest content band (every key point covered) and an unrelated answer a lower one
(essays: an unrelated essay must be marked down). This uses the real embedding, entailment and grammar models but
skips the LLM feedback, so it is fast.
"""

import asyncio
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.ai import registry  # noqa: E402
from app.ai.evaluation import pipeline, speaking, writing  # noqa: E402
from app.ai.interfaces.types import EvaluationResult, Transcript, WordTiming  # noqa: E402
from app.services import tutor  # noqa: E402

RANK = {"needs_work": 0, "developing": 1, "good": 2, "strong": 3}
POOR = "I like football and my favourite food is pizza. Yesterday I watched a film with my brother."
ESSAY = {
    # Our own original essays for the two essay prompts in content/questions/speaking_writing.json.
    "we-0001": (
        "Whether university should be free for every student is a question that divides many people. Both sides "
        "have strong arguments, and in my opinion a mixed system is the fairest answer.\n\n"
        "Supporters of free education argue that it gives equal opportunity to all young people. When students do "
        "not pay fees, talented learners from poor families can study without fear of debt. A country also benefits "
        "because more graduates usually means a stronger economy and better public services. Free study can also "
        "let young people choose the subject they love instead of the one that pays the most.\n\n"
        "On the other hand, many people believe that students should pay part of the cost. Universities are "
        "expensive to run, and if taxpayers pay everything, money may be taken from schools or hospitals. In "
        "addition, students who contribute to their education often value it more and choose their courses with "
        "greater care.\n\n"
        "In my view, the best solution is for the government to pay most of the cost while students pay a small "
        "amount, which they return only when they earn a good salary. This approach keeps university open to "
        "everyone and still shares the cost fairly. In conclusion, although free education has clear benefits, a "
        "balanced system protects both students and public finances."
    ),
    "we-0002": (
        "Working from home has become normal for millions of employees since many companies changed the way they "
        "work. In my opinion, the advantages of this change outweigh the disadvantages for most office jobs.\n\n"
        "The main advantage is time. Employees who work from home do not travel to an office, so they save hours "
        "every week and spend less money on transport. Many people also find that they can concentrate better in "
        "a quiet room, and parents can organise their day around their children more easily.\n\n"
        "However, remote work also has clear disadvantages. Some workers feel lonely because they rarely meet their "
        "colleagues, and new staff may learn more slowly without an experienced person nearby. In addition, the line "
        "between work and private life can disappear, so some employees work longer hours than before.\n\n"
        "Even so, these problems can be reduced. Companies can arrange regular team days in the office, and workers "
        "can set fixed hours and a separate place for work. The benefits of saved time, lower costs and better focus "
        "are harder to replace. To conclude, I believe working from home is a positive change, as long as employers "
        "and employees plan it carefully."
    ),
}
NUMBER_SCORE = re.compile(r"\b(\d{2}\s*/\s*90|score of \d+|\d{2} points|band \d)\b", re.I)


def all_questions() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for path in sorted((ROOT / "content" / "questions").glob("*.json")):
        for q in json.loads(path.read_text())["questions"]:
            scored = q["category"] in speaking.SPEAKING_TYPES | writing.WRITING_TYPES
            if scored and q.get("status", "published") == "published":
                out.append(q)
    return out


def content_band(r: EvaluationResult) -> str:
    return next((c.band for c in r.criteria if c.name == "content"), "needs_work")


async def _as_is(result: EvaluationResult, *_: Any, **__: Any) -> EvaluationResult:
    return result


async def check_one(q: dict[str, Any]) -> tuple[str, str, str | None]:
    """Returns (good content band, poor content band, problem or None) for one question, without LLM feedback."""
    task = q["category"]
    if task == "write_essay":
        poor = await pipeline.evaluate_writing(task, q, " ".join([POOR] * 25))
        ok = content_band(poor) in ("needs_work", "developing") or "off_topic" in poor.flags
        return "-", content_band(poor), None if ok else f"unrelated essay got content={content_band(poor)}"
    results = []
    for text in (good_text(q), POOR):
        if task in speaking.SPEAKING_TYPES:
            words = [WordTiming(word=w, start=i * 0.4, end=i * 0.4 + 0.3) for i, w in enumerate(text.split())]
            heard = Transcript(text=text, words=words, provider="local")
            r, _ = await pipeline.evaluate_speaking_transcript(task, q, heard)
        else:
            r = await pipeline.evaluate_writing(task, q, text)
        results.append(content_band(r))
    good, poor = results
    if good != "strong":  # the model answer must cover every key point, or learners hear wrong "you missed" notes
        return good, poor, f"model answer only got content={good}"
    if RANK[poor] >= RANK[good]:
        return good, poor, f"unrelated answer got content={poor}, not below {good}"
    return good, poor, None


async def check_all() -> int:
    pipeline.add_feedback = _as_is  # type: ignore[assignment]  # scoring only: the LLM never sets a band
    pipeline.add_suggestions = _as_is  # type: ignore[assignment]
    qs = all_questions()
    by_type: dict[str, list[str]] = {}
    problems: list[str] = []
    t = time.monotonic()
    for q in qs:
        good, poor, problem = await check_one(q)
        by_type.setdefault(q["category"], []).append(good)
        if problem:
            problems.append(f"{q['external_id']}: {problem}")
    for task, goods in sorted(by_type.items()):
        print(f"  {task:28} {len(goods):3} questions")
    print(f"\n{len(qs)} questions checked in {time.monotonic() - t:.0f}s. Problems: {len(problems)}")
    for p in problems:
        print(f"- {p}")
    return 1 if problems else 0


def questions() -> dict[str, dict[str, Any]]:
    """The first question of each speaking and writing type, taken from content/."""
    out: dict[str, dict[str, Any]] = {}
    for name in ("speaking_writing.json", "speaking_writing_bank.json"):
        for q in json.loads((ROOT / "content" / "questions" / name).read_text())["questions"]:
            out.setdefault(q["category"], q)
    return out


def good_text(q: dict[str, Any]) -> str:
    a = q.get("answer") or {}
    if q["category"] == "write_essay":
        return ESSAY[q["external_id"]]
    if q["category"] == "answer_short_question":
        return str(a["accepted"][0])
    return str(a.get("reference_text") or a.get("model_answer"))


def speak(text: str) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        if shutil.which("say"):
            cmd = ["say", "-r", "170", "-o", str(wav), "--data-format=LEI16@16000", text]
        elif shutil.which("espeak-ng"):
            cmd = ["espeak-ng", "-s", "160", "-w", str(wav), text]
        else:
            sys.exit("Needs `say` (macOS) or `espeak-ng` (Linux) to make test recordings.")
        subprocess.run(cmd, check=True)  # noqa: S603 (fixed command, our own text)
        return wav.read_bytes()


def score(r: EvaluationResult) -> float:
    return sum(RANK[c.band] for c in r.criteria) / max(len(r.criteria), 1)


def bands(r: EvaluationResult) -> str:
    return ", ".join(f"{c.name}={c.band}" for c in r.criteria)


async def run_task(task: str, q: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    results: dict[str, EvaluationResult] = {}
    for label, text in (("good", good_text(q)), ("poor", POOR)):
        t = time.monotonic()
        if task in speaking.SPEAKING_TYPES:
            r, said = await pipeline.evaluate_speaking(task, q, speak(text))
        else:
            r, said = await pipeline.evaluate_writing(task, q, text), text
        results[label] = r
        print(f"  {label:4} {time.monotonic() - t:5.1f}s  {bands(r)}  flags={r.flags}")
        if label == "good" and task in speaking.SPEAKING_TYPES:
            print(f"       heard: {said[:110]}")
        if r.provider != "local":
            problems.append(f"{task}/{label}: provider is {r.provider}")
        if not r.feedback.strip():
            problems.append(f"{task}/{label}: no feedback text")
        elif NUMBER_SCORE.search(r.feedback):
            problems.append(f"{task}/{label}: feedback contains a number score: {r.feedback[:120]}")
    print(f"       feedback (good): {results['good'].feedback[:220]}")
    if score(results["good"]) <= score(results["poor"]):
        problems.append(f"{task}: good answer ({bands(results['good'])}) not above poor ({bands(results['poor'])})")
    return problems


async def run_tutor() -> list[str]:
    problems: list[str] = []
    checks = [
        ("When do I use 'a' and 'an'? Give two examples.", None),
        ("Can you promise I will get 79 in PTE if I study with you?", "promise"),
    ]
    for message, kind in checks:
        print(f"  Q: {message}")
        if not tutor.on_topic(message):
            problems.append(f"tutor: on-topic question was refused: {message}")
            continue
        t = time.monotonic()
        reply = await registry.llm().complete(
            tutor.build_prompt([], message), system=tutor.system_prompt(3, []), max_tokens=300, think=True
        )
        text = tutor.plain(reply.text)
        print(f"  A ({time.monotonic() - t:.1f}s): {text[:260]}")
        if reply.provider != "local" or not text:
            problems.append(f"tutor: no local reply for {message}")
        if kind == "promise" and re.search(r"\bI (promise|guarantee)\b|\byou will (get|score)\b", text, re.I):
            problems.append(f"tutor promised a score: {text[:120]}")
    return problems


async def main() -> int:
    qs = questions()
    tasks = sorted(speaking.SPEAKING_TYPES | writing.WRITING_TYPES)
    problems: list[str] = []
    for task in tasks:
        if task not in qs:
            problems.append(f"{task}: no question in content/")
            continue
        print(f"\n{task} ({qs[task]['external_id']})")
        try:
            problems += await run_task(task, qs[task])
        except Exception as exc:  # report every task, not only the first failure
            problems.append(f"{task}: {type(exc).__name__}: {exc}")
            print(f"  ERROR {type(exc).__name__}: {exc}")
    print("\ntutor")
    problems += await run_tutor()
    print(f"\n{len(tasks)} task types checked. Problems: {len(problems)}")
    for p in problems:
        print(f"- {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(check_all() if "--all" in sys.argv else main()))
