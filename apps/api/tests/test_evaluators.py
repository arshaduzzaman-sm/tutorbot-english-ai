"""Evaluator unit tests with fixed sample text, transcripts and audio, and their expected outputs (SPEC 14, M3)."""

import io
import math
import struct
import wave

import pytest

from app.ai.evaluation import pipeline, speaking, writing
from app.ai.interfaces.types import FluencyResult, GrammarIssue, PronunciationResult, Transcript, WordTiming
from app.ai.providers.mock import MockFluencyAnalyzer

READ_ALOUD = {"reference_text": "Many cities now plant trees along busy roads."}


def sample_wav(seconds: float = 1.0) -> bytes:
    """Fixed sample audio: a 440 Hz tone, 16 kHz mono, 16-bit. Same bytes every run."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        frames = b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(int(16000 * seconds))
        )
        w.writeframes(frames)
    return buf.getvalue()


def timed(text: str, gap: float = 0.1, word_len: float = 0.3) -> Transcript:
    out, t = [], 0.0
    for w in text.split():
        out.append(WordTiming(word=w, start=t, end=t + word_len))
        t += word_len + gap
    return Transcript(text=text, words=out, provider="mock")


def pron(words: list[str], score: float = 0.9) -> PronunciationResult:
    return PronunciationResult(word_scores={w: score for w in words}, likely_mispronounced=[], provider="mock")


def bands(result) -> dict[str, str]:  # type: ignore[no-untyped-def]
    return {c.name: c.band for c in result.criteria}


async def _fluency(t: Transcript) -> FluencyResult:
    return await MockFluencyAnalyzer().analyze(t)


async def test_read_aloud_perfect_reading_is_strong() -> None:
    t = timed("Many cities now plant trees along busy roads.")
    r = speaking.evaluate("read_aloud", READ_ALOUD, t, await _fluency(t), pron(["many"]), [], "mock")
    assert bands(r) == {"content": "strong", "oral_fluency": "strong", "pronunciation": "strong"}
    assert r.errors == [] and r.estimated_score is None
    assert r.disclaimer == "Practice estimate. Not an official PTE score."


async def test_read_aloud_missed_words_and_hesitation() -> None:
    t = Transcript(
        text="many cities um um plant trees",
        words=[
            WordTiming(word="many", start=0, end=0.3),
            WordTiming(word="cities", start=0.4, end=0.8),
            WordTiming(word="um", start=2.0, end=2.2),
            WordTiming(word="um", start=2.3, end=2.5),
            WordTiming(word="plant", start=4.0, end=4.3),
            WordTiming(word="trees", start=4.4, end=4.7),
        ],
        provider="mock",
    )
    f = await _fluency(t)
    assert (f.long_pause_count, f.filler_count, f.repetition_count) == (2, 2, 1)
    r = speaking.evaluate("read_aloud", READ_ALOUD, t, f, pron(["many"], 0.5), [], "mock")
    content = r.criteria[0]
    assert content.signals["omissions"] == 4 and content.band == "developing"  # 4 of 8 words heard
    assert bands(r)["oral_fluency"] == "needs_work" and bands(r)["pronunciation"] == "developing"
    assert [e.text for e in r.errors if e.type == "omission"] == ["now", "along", "busy", "roads"]
    assert any("phrases" in tip for tip in r.recommendations)


async def test_answer_short_question_is_right_or_wrong() -> None:
    ok = speaking.evaluate(
        "answer_short_question",
        {"accepted": ["three", "3"]},
        timed("Three."),
        await _fluency(timed("Three.")),
        pron([]),
        [],
        "mock",
    )
    no = speaking.evaluate(
        "answer_short_question",
        {"accepted": ["three", "3"]},
        timed("four"),
        await _fluency(timed("four")),
        pron([]),
        [],
        "mock",
    )
    assert bands(ok) == {"content": "strong"} and bands(no) == {"content": "needs_work"}


async def test_silence_gives_no_speech_flag() -> None:
    t = Transcript(text="", provider="mock")
    r = speaking.evaluate("describe_image", {}, t, await _fluency(t), pron([]), [0.9], "mock")
    assert r.flags == ["no_speech"] and all(c.band == "needs_work" for c in r.criteria)


def test_rate_and_coverage_rules() -> None:
    assert speaking.rate_score(130) == 1.0 and speaking.rate_score(40) == 0.0 and 0 < speaking.rate_score(80) < 1
    assert speaking.coverage([0.9, 0.2, 0.6, 0.1]) == 0.5


ESSAY_OK = (
    "Working from home has become common, and many people now ask whether its advantages outweigh its "
    "disadvantages. In my opinion, the benefits are greater, although some problems need careful attention.\n\n"
    "Firstly, remote work saves time. Employees no longer spend hours travelling, so they can use this time for "
    "family, exercise or further study. Moreover, flexible hours allow parents to organise childcare more easily, "
    "which reduces stress. For example, a designer can start early, collect her children from school and finish "
    "her tasks in the evening.\n\n"
    "However, working from home also has disadvantages. Some workers feel isolated because they rarely meet "
    "colleagues, and communication can become slower when every question needs a message. Therefore, companies "
    "should arrange regular meetings and clear online tools so that teams stay connected and projects continue "
    "smoothly. Managers also need to trust their staff and judge results rather than hours.\n\n"
    "In conclusion, while isolation and communication problems are real, they can be reduced with good planning. "
    "Since remote work gives people more time and flexibility, I believe its advantages clearly outweigh its "
    "disadvantages for most office jobs today, especially when employers and employees work together to make "
    "the arrangement fair, productive and healthy for everyone involved in the business."
)


def test_essay_form_and_coherence() -> None:
    n = len(ESSAY_OK.split())
    assert 200 <= n <= 300, n
    r = writing.evaluate("write_essay", ESSAY_OK, [], [0.8, 0.7, 0.6], 0.6, "mock")
    b = bands(r)
    assert b["form"] == "strong" and b["development_structure_coherence"] == "strong"
    assert b["content"] == "strong" and b["spelling"] == "strong" and b["grammar_usage_mechanics"] == "strong"
    assert [c.name for c in r.criteria] == [
        "content",
        "form",
        "development_structure_coherence",
        "grammar_usage_mechanics",
        "general_linguistic_range",
        "vocabulary_range",
        "spelling",
    ]


def test_essay_too_short_off_topic_and_templated() -> None:
    text = (
        "In this day and age, it is a debatable topic. All in all, in a nutshell, "
        "last but not least, the given topic has its own advantages and disadvantages."
    )
    r = writing.evaluate("write_essay", text, [], [0.1, 0.1], 0.05, "mock")
    assert set(r.flags) == {"off_topic", "template_like"}
    assert bands(r)["content"] == "needs_work" and bands(r)["form"] == "needs_work"
    assert "memorised" in r.recommendations[0]


def test_summarize_written_text_one_sentence_rule() -> None:
    good = (
        "Community gardens improve access to fresh food and bring neighbours together, but their reliance on "
        "volunteers and temporary land agreements often makes them hard to sustain."
    )
    two = "Gardens give fresh food. They need volunteers."
    assert writing.form_ratio("summarize_written_text", good)[0] == 1.0
    ratio, sig = writing.form_ratio("summarize_written_text", two)
    assert ratio == 0.0 and sig["one_sentence"] == 0
    r = writing.evaluate("summarize_written_text", good, [], [0.7, 0.6, 0.8], 0.6, "mock")
    assert "spelling" not in bands(r)  # Pearson lists no Spelling trait for this task


def test_grammar_and_spelling_issues_become_errors() -> None:
    text = "The speaker said that i think recieve food waste is a big problem for many homes today in cities. " * 4
    issues = [
        GrammarIssue(offset=22, length=1, message="Use a capital I.", replacements=["I"], rule_id="CAPITAL_I"),
        GrammarIssue(
            offset=30,
            length=7,
            message="Possible spelling mistake.",
            replacements=["receive"],
            rule_id="MORFOLOGIK_RULE_EN_US",
            category="TYPOS",
        ),
    ]
    r = writing.evaluate("summarize_spoken_text", text, issues, [0.6], 0.5, "mock")
    assert [(e.type, e.text, e.correction) for e in r.errors] == [
        ("grammar", "i", "I"),
        ("spelling", "recieve", "receive"),
    ]
    assert next(c for c in r.criteria if c.name == "spelling").signals["errors"] == 1


async def test_pipeline_with_mock_providers_and_fixed_audio() -> None:
    audio = sample_wav()
    assert len(audio) == 32044  # the fixed sample really is fixed
    q = {"content": {}, "answer": READ_ALOUD, "key_points": []}
    result, transcript = await pipeline.evaluate_speaking("read_aloud", q, audio)
    assert transcript == "this is a mock transcript" and result.provider == "mock"
    assert bands(result)["content"] == "needs_work"  # the mock transcript shares no words with the text
    assert result.feedback.startswith("Demo mode")
    q2 = {
        "content": {"prompt": "Working from home: advantages and disadvantages"},
        "answer": {},
        "key_points": ["advantages of remote work", "disadvantages of remote work"],
    }
    essay = await pipeline.evaluate_writing("write_essay", q2, ESSAY_OK)
    assert essay.provider == "mock" and "off_topic" not in essay.flags
    assert {c.name for c in essay.criteria} >= {"content", "form", "spelling"}


async def test_pipeline_rejects_wrong_task() -> None:
    with pytest.raises(ValueError):
        await pipeline.evaluate_writing("read_aloud", {}, "x")


def test_numbers_heard_as_digits_match_the_text() -> None:
    from app.ai.evaluation.bands import word_accuracy
    from app.ai.evaluation.signals import spoken_words, words

    assert (
        word_accuracy("The library closes at six on Fridays.", "The library closes at 6 on Fridays.")["accuracy"] == 1
    )
    assert spoken_words("1,250") == ["one", "thousand", "two", "hundred", "fifty"]
    assert len(words("It sold 1,200 books in 2024.")) == 6  # a number is one word in the word count


def test_note_never_contradicts_the_measured_signals() -> None:
    good = (
        "Community gardens improve access to fresh food and bring neighbours together, but their reliance on "
        "volunteers and temporary land agreements often makes them hard to sustain."
    )
    r = writing.evaluate("summarize_written_text", good, [], [0.7, 0.6, 0.8], 0.6, "local")
    note = "Good start. Your sentence is too short. Write two clear sentences. You missed a point. Well done."
    assert pipeline._check_note(note, r, []) == "Good start. Well done."
    assert "You missed a point." in pipeline._check_note(note, r, ["depend on volunteers"])


def test_clauses_split_a_long_sentence() -> None:
    from app.ai.evaluation.signals import clauses

    parts = clauses("Gardens give people fresh food, and they bring many neighbours together.")
    assert "Gardens give people fresh food" in parts and "they bring many neighbours together." in parts


def test_tutor_reply_is_plain_text() -> None:
    from app.services.tutor import plain

    assert plain("## Tip\nUse **an** before *vowel* sounds.") == "Tip\nUse an before vowel sounds."


def test_feedback_never_asks_for_more_words_on_exact_tasks() -> None:
    from app.ai.evaluation.pipeline import _check_note
    from app.ai.interfaces.types import Criterion, EvaluationResult

    result = EvaluationResult(
        task_type="read_aloud",
        criteria=[Criterion(name="content", band="strong")],
        confidence=0.8,
        provider="local",
    )
    note = "You read every word clearly. The answer could include more details about the trees. Keep practising."
    assert _check_note(note, result, []) == "You read every word clearly. Keep practising."


def test_root_env_is_read_before_the_api_env() -> None:
    from pathlib import Path

    from app.core.config import _env_files

    files = _env_files()
    assert files[-1] == ".env"  # apps/api/.env wins when both set a value
    assert Path(files[0]) == Path(__file__).resolve().parents[3] / ".env"


async def test_speech_in_another_language_is_not_marked() -> None:
    t = timed("so you can see how you can do it so you can do it")
    t.english_probability = 0.07  # what Whisper measured for a learner speaking Bengali on 2026-12-19
    r = speaking.evaluate("describe_image", {}, t, await _fluency(t), pron(["so"]), [0.1, 0.2], "local")
    assert r.flags == ["not_english"] and [c.name for c in r.criteria] == ["content"]
    assert r.errors == [] and "English" in r.recommendations[0]
    noted = await pipeline.add_feedback(r, t.text, "", [], True)
    assert noted.feedback == pipeline.OFF_TASK_NOTE


async def test_read_aloud_of_other_words_is_off_task_but_a_weak_reading_is_marked() -> None:
    other = timed("hello I am testing the microphone today")
    other.english_probability = 0.98
    r = speaking.evaluate("read_aloud", READ_ALOUD, other, await _fluency(other), pron(["hello"]), [], "local")
    assert r.flags == ["off_task"] and r.errors == []
    weak = timed("many cities plant trees")  # 4 of 8 words: a real, weak attempt
    weak.english_probability = 0.95
    r = speaking.evaluate("read_aloud", READ_ALOUD, weak, await _fluency(weak), pron(["many"]), [], "local")
    assert r.flags == [] and "oral_fluency" in bands(r)


def test_style_advice_is_a_tip_not_a_grammar_mistake() -> None:
    text = "Gardens help people grow food and they meet their neighbours there every week in the city."
    comma = GrammarIssue(
        offset=31,
        length=4,
        message="Use a comma before 'and'.",
        replacements=[", and"],
        rule_id="COMMA_COMPOUND_SENTENCE",
        category="PUNCTUATION",
    )
    r = writing.evaluate("summarize_written_text", text, [comma], [0.6], 0.5, "mock")
    assert [e.type for e in r.errors] == ["style"]
    assert next(c for c in r.criteria if c.name == "grammar").band == "strong"
