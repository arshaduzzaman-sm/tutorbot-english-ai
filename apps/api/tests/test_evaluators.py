"""Evaluator unit tests with fixed sample text, transcripts and audio, and their expected outputs (SPEC 14, M3)."""

import io
import math
import struct
import wave

import pytest

from app.ai.evaluation import pipeline, speaking, writing
from app.ai.interfaces.types import FluencyResult, GrammarIssue, PronunciationResult, Transcript, WordTiming
from app.ai.providers.mock import MockFluencyAnalyzer

REPEAT = {"reference_text": "Many cities now plant trees along busy roads."}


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


async def test_listen_and_repeat_perfect_repetition_is_strong() -> None:
    t = timed("Many cities now plant trees along busy roads.")
    r = speaking.evaluate("listen_and_repeat", REPEAT, t, await _fluency(t), pron(["many"]), [], "mock")
    assert bands(r) == {"content": "strong", "oral_fluency": "strong", "pronunciation": "strong"}
    assert r.errors == [] and r.estimated_score is None
    assert r.disclaimer == "Practice estimate. Not an official TOEFL score."


async def test_listen_and_repeat_missed_words_and_hesitation() -> None:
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
    r = speaking.evaluate("listen_and_repeat", REPEAT, t, f, pron(["many"], 0.5), [], "mock")
    content = r.criteria[0]
    assert content.signals["omissions"] == 4 and content.band == "developing"  # 4 of 8 words heard
    assert bands(r)["oral_fluency"] == "needs_work" and bands(r)["pronunciation"] == "developing"
    assert [e.text for e in r.errors if e.type == "omission"] == ["now", "along", "busy", "roads"]
    assert any("phrases" in tip for tip in r.recommendations)


async def test_interview_rewards_relevant_developed_answers() -> None:
    long = (
        "I usually spend my free time playing football with my friends because it helps me relax after a long day "
        "of classes. For example, every Saturday morning we meet at the park near our dorm and play for two hours, "
        "and afterwards we often cook lunch together, which is a great way to make new friends at university."
    )
    t = timed(long)
    good = speaking.evaluate("take_an_interview", {}, t, await _fluency(t), pron(["football"]), [0.6], "mock")
    short = speaking.evaluate(
        "take_an_interview", {}, timed("Football."), await _fluency(timed("Football.")), pron([]), [0.6], "mock"
    )
    off = speaking.evaluate("take_an_interview", {}, t, await _fluency(t), pron(["football"]), [0.05], "mock")
    assert bands(good)["content"] == "strong" and set(bands(good)) == {"content", "oral_fluency", "pronunciation"}
    assert bands(short)["content"] in ("needs_work", "developing")
    assert good.criteria[0].signals["ratio"] > off.criteria[0].signals["ratio"]
    assert any("example" in tip for tip in short.recommendations)


async def test_silence_gives_no_speech_flag() -> None:
    t = Transcript(text="", provider="mock")
    r = speaking.evaluate("take_an_interview", {}, t, await _fluency(t), pron([]), [0.9], "mock")
    assert r.flags == ["no_speech"] and all(c.band == "needs_work" for c in r.criteria)


def test_rate_and_coverage_rules() -> None:
    assert speaking.rate_score(130) == 1.0 and speaking.rate_score(40) == 0.0 and 0 < speaking.rate_score(80) < 1
    assert speaking.coverage([0.9, 0.2, 0.6, 0.1]) == 0.5


EMAIL_OK = (
    "Dear Dr. Patel,\n\n"
    "I am writing because I would like to apply for the summer research assistant position. Your lectures on water "
    "quality made me want to learn how real field research is carried out.\n\n"
    "Last semester I completed the statistics course, and I am comfortable entering and cleaning data in "
    "spreadsheets. I also helped my community group collect river samples last spring, so I understand how "
    "careful the work needs to be.\n\n"
    "Could you tell me how many hours per week the position would require?\n\n"
    "Thank you for your time.\n\nSincerely,\nMaria"
)
DISCUSSION_OK = (
    "I agree more with Kelly, although Omar makes a fair point about searching. Deep understanding needs focus, "
    "and screens make it too easy to switch tasks. For example, last semester I read the same history chapter on my "
    "laptop and on paper. On the laptop I kept opening other tabs, so I remembered much less. However, digital tools "
    "are still useful for quick look-ups. Therefore, I think students should read important texts on paper and use "
    "e-books mainly for searching and checking details. This balanced approach keeps the advantages that Omar "
    "describes while protecting the concentration that Kelly values, and it costs nothing to try."
)


def test_email_has_conventions_and_development() -> None:
    n = len(EMAIL_OK.split())
    assert 80 <= n <= 150, n
    r = writing.evaluate("write_email", EMAIL_OK, [], [0.8, 0.7, 0.6], 0.6, "mock")
    b = bands(r)
    assert [c.name for c in r.criteria] == ["content", "development", "conventions", "grammar", "vocabulary"]
    assert b["content"] == "strong" and b["conventions"] == "strong" and b["grammar"] == "strong"
    rude = writing.evaluate("write_email", "Send me the info about the job now. I want it.", [], [0.2], 0.4, "mock")
    assert bands(rude)["conventions"] == "needs_work" and bands(rude)["development"] == "needs_work"
    assert any("greeting" in t for t in rude.recommendations)


def test_discussion_post_criteria_and_off_topic_template() -> None:
    r = writing.evaluate("academic_discussion", DISCUSSION_OK, [], [], 0.6, "mock")
    assert [c.name for c in r.criteria] == ["content", "development", "grammar", "vocabulary"]
    assert bands(r)["content"] == "strong" and bands(r)["development"] in ("good", "strong")
    text = (
        "In this day and age, it is a debatable topic. All in all, in a nutshell, "
        "last but not least, the given topic has its own advantages and disadvantages."
    )
    bad = writing.evaluate("academic_discussion", text, [], [], 0.05, "mock")
    assert set(bad.flags) == {"off_topic", "template_like"}
    assert bands(bad)["content"] == "needs_work" and "memorised" in bad.recommendations[0]


def test_length_guide_is_soft() -> None:
    assert writing.form_ratio("academic_discussion", DISCUSSION_OK)[0] == 1.0
    short_ratio, sig = writing.form_ratio("academic_discussion", "I agree with Kelly because paper helps me focus.")
    assert short_ratio == 0.0 and sig["min_words"] == 100
    long_ratio, _ = writing.form_ratio("write_email", " ".join(["word"] * 200))
    assert long_ratio == 0.8  # a little long is only a little worse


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
    r = writing.evaluate("academic_discussion", text, issues, [], 0.5, "mock")
    assert [(e.type, e.text, e.correction) for e in r.errors] == [
        ("grammar", "i", "I"),
        ("spelling", "recieve", "receive"),
    ]
    g = next(c for c in r.criteria if c.name == "grammar").signals
    assert g["issues"] == 1 and g["spelling"] == 1


async def test_pipeline_with_mock_providers_and_fixed_audio() -> None:
    audio = sample_wav()
    assert len(audio) == 32044  # the fixed sample really is fixed
    q = {"content": {}, "answer": REPEAT, "key_points": []}
    result, transcript = await pipeline.evaluate_speaking("listen_and_repeat", q, audio)
    assert transcript == "this is a mock transcript" and result.provider == "mock"
    assert bands(result)["content"] == "needs_work"  # the mock transcript shares no words with the text
    assert result.feedback.startswith("Demo mode")
    q2 = {
        "content": {"prompt": "Do students learn better from printed books or from screens?"},
        "answer": {},
        "key_points": [],
    }
    post = await pipeline.evaluate_writing("academic_discussion", q2, DISCUSSION_OK)
    assert post.provider == "mock" and "off_topic" not in post.flags
    assert {c.name for c in post.criteria} == {"content", "development", "grammar", "vocabulary"}
    q3 = {"content": {"audio_script": "What do you usually do in your free time?"}, "answer": {}}
    interview, _ = await pipeline.evaluate_speaking("take_an_interview", q3, audio)
    assert interview.provider == "mock" and "relevance" in interview.criteria[0].signals


async def test_pipeline_rejects_wrong_task() -> None:
    with pytest.raises(ValueError):
        await pipeline.evaluate_writing("listen_and_repeat", {}, "x")


def test_numbers_heard_as_digits_match_the_text() -> None:
    from app.ai.evaluation.bands import word_accuracy
    from app.ai.evaluation.signals import spoken_words, words

    assert (
        word_accuracy("The library closes at six on Fridays.", "The library closes at 6 on Fridays.")["accuracy"] == 1
    )
    assert spoken_words("1,250") == ["one", "thousand", "two", "hundred", "fifty"]
    assert len(words("It sold 1,200 books in 2024.")) == 6  # a number is one word in the word count


def test_note_never_contradicts_the_measured_signals() -> None:
    r = writing.evaluate("academic_discussion", DISCUSSION_OK, [], [], 0.6, "local")
    note = "Good start. Your post is too short. Write more words. You missed a point. Well done."
    assert pipeline._check_note(note, r, []) == "Good start. Well done."
    assert "You missed a point." in pipeline._check_note(note, r, ["respond to a classmate"])
    short = writing.evaluate("academic_discussion", "I agree with Kelly.", [], [], 0.6, "local")
    assert "too short" in pipeline._check_note(note, short, [])


def test_clauses_split_a_long_sentence() -> None:
    from app.ai.evaluation.signals import clauses

    parts = clauses("Gardens give people fresh food, and they bring many neighbours together.")
    assert "Gardens give people fresh food" in parts and "they bring many neighbours together." in parts


def test_tutor_reply_is_plain_text() -> None:
    from app.services.tutor import plain

    assert plain("## Tip\nUse **an** before *vowel* sounds.") == "Tip\nUse an before *vowel* sounds."
