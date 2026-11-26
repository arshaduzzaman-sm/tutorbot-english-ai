"""Speaking evaluators (SPEC 7.1 steps 3-6). Pure functions: signals in, bands out. Unit-tested.

Task types: TOEFL iBT 2026 Listen and Repeat (7 sentences) and Take an Interview (4 questions, 45 s each). ETS scores
both 0-5 with AI, looking at accuracy of repetition, intelligibility, fluency, elaboration, grammar and vocabulary
(ETS 2026 test specifications, checked 2026-11-26). How we turn signals into bands is our own practice method, NOT
ETS scoring: results are labelled a practice estimate.
"""

from typing import Any

from app.ai.evaluation.bands import ratio_to_band, word_accuracy
from app.ai.evaluation.signals import FILLERS, clamp, spoken_words, words
from app.ai.interfaces.types import (
    Criterion,
    EvaluationError,
    EvaluationResult,
    FluencyResult,
    PronunciationResult,
    ProviderName,
    Transcript,
)

SPEAKING_TYPES = {"listen_and_repeat", "take_an_interview"}
REFERENCE_TYPES = {"listen_and_repeat"}
# Longest recording we accept per task, in seconds. Take an Interview: 45 s (ETS). Listen and Repeat: ETS does not
# publish a time, so we allow 20 s (our choice, verified=false). A small margin covers start/stop delay.
MAX_SECONDS = {"listen_and_repeat": 20, "take_an_interview": 50}
# Words in a well-developed 45-second interview answer (about 110 words per minute). Our own practice heuristic.
INTERVIEW_TARGET_WORDS = 70
# Comfortable speaking rate band in words per minute. Our own practice heuristic, not an ETS rule.
WPM_LOW, WPM_HIGH = 100.0, 170.0


def rate_score(wpm: float) -> float:
    if WPM_LOW <= wpm <= WPM_HIGH:
        return 1.0
    if wpm < WPM_LOW:
        return clamp((wpm - 40) / (WPM_LOW - 40))
    return clamp(1 - (wpm - WPM_HIGH) / 90)


def fluency_ratio(f: FluencyResult) -> float:
    penalty = min(0.6, 0.12 * f.long_pause_count + 0.06 * f.filler_count + 0.06 * f.repetition_count)
    return clamp(rate_score(f.words_per_minute) * (1 - penalty))


def coverage(similarities: list[float], threshold: float = 0.5) -> float:
    """Share of key points that the response covers (best sentence similarity >= threshold)."""
    if not similarities:
        return 0.0
    return clamp(sum(1 for s in similarities if s >= threshold) / len(similarities))


def _content(
    task: str, answer: dict[str, Any], spoken: str, key_point_sims: list[float]
) -> tuple[float, dict[str, Any]]:
    if task in REFERENCE_TYPES:
        clean = " ".join(w for w in spoken_words(spoken) if w not in FILLERS)  # fillers count in fluency, not content
        acc = word_accuracy(str(answer.get("reference_text", "")), clean)
        return float(acc["accuracy"]), dict(acc)
    # Take an Interview: relevance (similarity of the answer to the interviewer's question) plus elaboration.
    n = len(spoken_words(spoken))
    elaboration = clamp(n / INTERVIEW_TARGET_WORDS)
    relevance = clamp(max(key_point_sims) * 2) if key_point_sims else 1.0
    return clamp(0.5 * relevance + 0.5 * elaboration), {
        "relevance": round(relevance, 3),
        "words": n,
        "elaboration": round(elaboration, 3),
    }


def evaluate(
    task: str,
    answer: dict[str, Any],
    transcript: Transcript,
    fluency: FluencyResult,
    pronunciation: PronunciationResult,
    key_point_sims: list[float],
    provider: ProviderName,
) -> EvaluationResult:
    spoken = transcript.text.strip()
    if not words(spoken):
        crit0 = [Criterion(name=n, band="needs_work", signals={"ratio": 0.0}) for n in ("content", "oral_fluency")]
        return EvaluationResult(
            task_type=task,
            criteria=crit0,
            weaknesses=["We could not hear any words in the recording."],
            recommendations=["Check your microphone, speak a little louder and start speaking after the tone."],
            flags=["no_speech"],
            confidence=0.2,
            provider=provider,
        )

    content_ratio, content_signals = _content(task, answer, spoken, key_point_sims)
    crit: list[Criterion] = []
    crit.append(
        Criterion(
            name="content",
            band=ratio_to_band(content_ratio),
            signals={"ratio": content_ratio, **content_signals},
            explanation=_content_text(task, content_ratio),
        )
    )
    errors: list[EvaluationError] = []
    fr = fluency_ratio(fluency)
    crit.append(
        Criterion(
            name="oral_fluency",
            band=ratio_to_band(fr),
            signals={
                "ratio": fr,
                "words_per_minute": fluency.words_per_minute,
                "long_pauses": fluency.long_pause_count,
                "fillers": fluency.filler_count,
                "repetitions": fluency.repetition_count,
            },
            explanation=(
                f"You spoke at about {round(fluency.words_per_minute)} words per minute with "
                f"{fluency.long_pause_count} long pause(s) and {fluency.filler_count} filler word(s)."
            ),
        )
    )
    scores = list(pronunciation.word_scores.values())
    pr = clamp(sum(scores) / len(scores)) if scores else 0.0
    crit.append(
        Criterion(
            name="pronunciation",
            band=ratio_to_band(pr),
            signals={"ratio": pr, "likely_mispronounced": len(pronunciation.likely_mispronounced)},
            explanation=(
                "Words that may not have been clear: " + ", ".join(pronunciation.likely_mispronounced[:8])
                if pronunciation.likely_mispronounced
                else "Most words sounded clear."
            ),
        )
    )
    errors += [
        EvaluationError(type="pronunciation", text=w, explanation="This word may not have been clear.")
        for w in pronunciation.likely_mispronounced[:10]
    ]
    if task in REFERENCE_TYPES:
        errors += _missed_words(str(answer.get("reference_text", "")), spoken)

    strengths = [_label(c.name) for c in crit if c.band in ("good", "strong")]
    weaknesses = [_label(c.name) for c in crit if c.band in ("needs_work", "developing")]
    return EvaluationResult(
        task_type=task,
        criteria=crit,
        errors=errors[:20],
        strengths=[f"{s}: well done." for s in strengths],
        weaknesses=[f"{w}: needs more practice." for w in weaknesses],
        recommendations=_tips(task, crit),
        confidence=0.4 if provider == "mock" else 0.7,
        provider=provider,
    )


def _missed_words(reference: str, spoken: str) -> list[EvaluationError]:
    said = spoken_words(spoken)
    out = []
    for i, w in enumerate(spoken_words(reference)):
        if w in said:
            said.remove(w)
        else:
            out.append(EvaluationError(type="omission", position=i, text=w, explanation="This word was not heard."))
    return out


LABELS = {
    "content": "Content",
    "oral_fluency": "Oral fluency",
    "pronunciation": "Pronunciation",
}


def _label(name: str) -> str:
    return LABELS.get(name, name.replace("_", " ").capitalize())


def _content_text(task: str, ratio: float) -> str:
    pct = round(ratio * 100)
    if task in REFERENCE_TYPES:
        return f"About {pct}% of the words in the text were heard in your recording."
    return f"Relevance and development of your answer: about {pct}% of a full answer."


def _tips(task: str, crit: list[Criterion]) -> list[str]:
    weak = {c.name for c in crit if c.band in ("needs_work", "developing")}
    tips = []
    if "content" in weak and task in REFERENCE_TYPES:
        tips.append("Repeat every word in the same order. Copy the speaker's rhythm; do not stop to correct yourself.")
    elif "content" in weak:
        tips.append("Answer the question in your first sentence, then add a reason and an example. Use the 45 seconds.")
    if "oral_fluency" in weak:
        tips.append("Speak in phrases at a steady speed. Avoid long pauses and words like 'um'.")
    if "pronunciation" in weak:
        tips.append("Practise the highlighted words slowly, then at normal speed.")
    return tips or ["Good work. Try a harder question next."]
