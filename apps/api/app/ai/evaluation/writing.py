"""Writing evaluators: TOEFL iBT 2026 Write an Email and Write for an Academic Discussion (SPEC 5 Module 6, 7.1).

Pure functions: text + grammar issues + similarities in, bands out. ETS scores both tasks 0-5 with AI, looking at
task achievement, elaboration, register (email), coherence, grammar and vocabulary (ETS 2026 test specifications,
checked 2026-11-26). ETS publishes no word limits; our length guide (email 80-150, discussion 100+) is a practice
choice (verified=false). How we turn the signals into bands is our own practice method, NOT ETS scoring.
"""

import re
from typing import Any

from app.ai.evaluation.bands import ratio_to_band
from app.ai.evaluation.signals import clamp, sentences, words
from app.ai.interfaces.types import Criterion, EvaluationError, EvaluationResult, GrammarIssue, ProviderName

WRITING_TYPES = {"write_email", "academic_discussion"}
# Practice length guide (min, comfortable max). Not an ETS rule: ETS gives no word count.
WORD_LIMITS = {"write_email": (80, 150), "academic_discussion": (100, 200)}
GREETING = re.compile(r"^\s*(dear|hi|hello|good (morning|afternoon|evening))\b", re.I)
CLOSING = re.compile(
    r"\b(regards|sincerely|best( wishes)?|thank you|thanks|cheers|yours|warm wishes|all the best)\b"
    r"[^\n]{0,40}\n?[^\n]{0,40}$",
    re.I,
)
MAX_CHARS = 4000
LINKERS = {
    "however",
    "therefore",
    "moreover",
    "furthermore",
    "although",
    "because",
    "while",
    "whereas",
    "firstly",
    "secondly",
    "finally",
    "consequently",
    "instead",
    "overall",
    "conclusion",
    "example",
    "addition",
    "similarly",
    "nevertheless",
    "despite",
    "since",
    "thus",
    "but",
    "also",
}
# Phrases that appear in memorised "template" answers shared online. Using a few is fine; many is a warning sign.
TEMPLATE_PHRASES = (
    "in this day and age",
    "it is a debatable topic",
    "has its own advantages and disadvantages",
    "in a nutshell",
    "this essay will discuss",
    "the given topic",
    "there are many reasons for this",
    "it is a matter of debate",
    "all in all",
    "last but not least",
)
OFF_TOPIC_BELOW = 0.15


def is_spelling(issue: GrammarIssue) -> bool:
    return issue.category.upper() in {"TYPOS", "SPELLING"} or issue.rule_id.upper().startswith(
        ("MORFOLOGIK", "HUNSPELL", "SPELL")
    )


def form_ratio(task: str, text: str) -> tuple[float, dict[str, Any]]:
    """Development: enough words to elaborate. Short answers lose most; long ones are only a little worse."""
    n = len(words(text))
    low, high = WORD_LIMITS[task]
    signals: dict[str, Any] = {"word_count": n, "min_words": low, "max_words": high}
    if low <= n <= high:
        return 1.0, signals
    if n < low:
        return clamp((n - low * 0.4) / (low * 0.6)), signals
    return (0.8 if n <= high * 1.6 else 0.6), signals


def conventions_ratio(text: str) -> tuple[float, dict[str, Any]]:
    """Email register: a greeting, a closing and more than one paragraph."""
    stripped = text.strip()
    greeting = bool(GREETING.search(stripped))
    closing = bool(CLOSING.search(stripped))
    paragraphs = len([p for p in re.split(r"\n\s*\n", stripped) if p.strip()])
    ratio = 0.4 * greeting + 0.4 * closing + 0.2 * (paragraphs >= 2)
    return ratio, {"greeting": int(greeting), "closing": int(closing), "paragraphs": paragraphs}


def vocabulary_ratio(text: str) -> tuple[float, dict[str, Any]]:
    ws = words(text)
    if not ws:
        return 0.0, {"unique_ratio": 0, "long_word_share": 0}
    unique = len(set(ws)) / len(ws)
    long_share = sum(1 for w in ws if len(w) >= 7) / len(ws)
    ratio = clamp(min(1, unique / 0.6) * 0.6 + min(1, long_share / 0.2) * 0.4)
    return ratio, {"unique_ratio": round(unique, 3), "long_word_share": round(long_share, 3)}


def coherence_ratio(text: str) -> tuple[float, dict[str, Any]]:
    paragraphs = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    linkers = sum(1 for w in words(text) if w in LINKERS)
    ratio = clamp(min(1, len(paragraphs) / 2) * 0.3 + min(1, linkers / 4) * 0.7)
    return ratio, {"paragraphs": len(paragraphs), "linking_words": linkers}


def template_hits(text: str) -> int:
    low = text.lower()
    return sum(1 for p in TEMPLATE_PHRASES if p in low)


def evaluate(
    task: str,
    text: str,
    issues: list[GrammarIssue],
    key_point_sims: list[float],
    topic_similarity: float,
    provider: ProviderName,
    off_topic_below: float = OFF_TOPIC_BELOW,
) -> EvaluationResult:
    n = max(len(words(text)), 1)
    flags: list[str] = []
    if topic_similarity < off_topic_below:
        flags.append("off_topic")
    templ = template_hits(text)
    if templ >= 3:
        flags.append("template_like")

    covered = sum(1 for s in key_point_sims if s >= 0.5)
    content = clamp(covered / len(key_point_sims)) if key_point_sims else clamp(topic_similarity * 2)
    if "off_topic" in flags:
        content = 0.0
    fr, form_signals = form_ratio(task, text)
    spelling = [i for i in issues if is_spelling(i)]
    grammar = [i for i in issues if not is_spelling(i)]
    gr = clamp(1 - ((len(grammar) + 0.5 * len(spelling)) / n * 100) / 10)

    cr, coh = coherence_ratio(text)
    vr, vocab_signals = vocabulary_ratio(text)
    crit = [
        Criterion(
            name="content",
            band=ratio_to_band(content),
            signals={
                "ratio": content,
                "key_points": len(key_point_sims),
                "key_points_covered": covered,
                "topic_similarity": round(topic_similarity, 3),
            },
            explanation=(
                "Your answer does not seem to be about the topic."
                if "off_topic" in flags
                else f"You covered {covered} of {len(key_point_sims)} things the task asks for."
                if key_point_sims
                else "How closely your answer stays on the topic."
            ),
        ),
        Criterion(
            name="development",
            band=ratio_to_band(min(1.0, 0.6 * fr + 0.4 * cr)),
            signals={"ratio": round(min(1.0, 0.6 * fr + 0.4 * cr), 4), **form_signals, **coh},
            explanation=_form_text(task, form_signals) + f" {coh['linking_words']} linking word(s).",
        ),
    ]
    if task == "write_email":
        conv, conv_signals = conventions_ratio(text)
        crit.append(
            Criterion(
                name="conventions",
                band=ratio_to_band(conv),
                signals={"ratio": conv, **conv_signals},
                explanation=(
                    ("Greeting: yes. " if conv_signals["greeting"] else "Start with a greeting (Dear ...,). ")
                    + ("Closing: yes." if conv_signals["closing"] else "End with a polite closing (Best regards,).")
                ),
            )
        )
    crit += [
        Criterion(
            name="grammar",
            band=ratio_to_band(gr),
            signals={"ratio": gr, "issues": len(grammar), "spelling": len(spelling)},
            explanation=f"{len(grammar)} grammar issue(s) and {len(spelling)} spelling mistake(s) found."
            if grammar or spelling
            else "The grammar checker found no definite mistakes.",
        ),
        Criterion(
            name="vocabulary",
            band=ratio_to_band(vr),
            signals={"ratio": vr, **vocab_signals},
            explanation=_vocab_text(vocab_signals),
        ),
    ]

    errors = [
        EvaluationError(
            type="spelling" if is_spelling(i) else "grammar",
            position=i.offset,
            text=text[i.offset : i.offset + i.length],
            correction=i.replacements[0] if i.replacements else "",
            explanation=i.message,
        )
        for i in issues[:30]
    ]
    weak = [c for c in crit if c.band in ("needs_work", "developing")]
    recommendations = [_TIPS[c.name] for c in weak if c.name in _TIPS]
    if "template_like" in flags:
        recommendations.insert(0, "Your answer uses many memorised phrases. Write your own sentences about this topic.")
    return EvaluationResult(
        task_type=task,
        criteria=crit,
        errors=errors,
        strengths=[f"{_label(c.name)}: well done." for c in crit if c.band in ("good", "strong")],
        weaknesses=[f"{_label(c.name)}: needs more practice." for c in weak],
        recommendations=recommendations or ["Good work. Try a harder question next."],
        flags=flags,
        confidence=0.4 if provider == "mock" else 0.7,
        provider=provider,
    )


def _form_text(task: str, s: dict[str, Any]) -> str:
    return f"{s['word_count']} words (our practice guide: {s['min_words']} to {s['max_words']})."


def _vocab_text(s: dict[str, Any]) -> str:
    return (
        f"{round(s['unique_ratio'] * 100)}% of your words are different words; "
        f"{round(s['long_word_share'] * 100)}% are longer words."
    )


_TIPS = {
    "content": "Answer every part of the task. For an email, cover each point listed; for a discussion, give your "
    "opinion and say how it relates to the other posts.",
    "development": "Add a reason and a specific example for each idea, and join ideas with linking words.",
    "conventions": "Open with a greeting, state why you are writing, and finish with a polite closing and your name.",
    "grammar": "Read your answer again slowly and fix each highlighted grammar or spelling issue.",
    "vocabulary": "Use exact words from the topic, and avoid repeating the same word many times.",
}
LABELS = {"conventions": "Tone and email conventions"}


def _label(name: str) -> str:
    return LABELS.get(name, name.replace("_", " ").capitalize())


def key_point_texts(answer: dict[str, Any], key_points: list[str]) -> list[str]:
    """What the content check compares against: the question's key points, else model answer sentences."""
    if key_points:
        return key_points
    return sentences(str(answer.get("model_answer", "")))
