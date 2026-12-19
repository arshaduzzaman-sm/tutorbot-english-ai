"""Local providers (SPEC 6.2). Heavy libraries are imported lazily, only when a provider is first used.

- Speech-to-text: faster-whisper with word timestamps; its `vad_filter` runs Silero VAD to skip silence.
- Pronunciation: a proxy from Whisper's per-word confidence aligned to the reference text (see docs/DECISIONS.md;
  a wav2vec2 phoneme model is a later upgrade).
- Fluency: the same timestamp calculation as the mock (deterministic).
- Grammar: LanguageTool server over HTTP (docker compose --profile ai).
- Embeddings: sentence-transformers.
- LLM: Ollama over HTTP.
- TTS: Kokoro runs offline in scripts/generate_audio.py only; learners never trigger TTS live.
If something is missing, a clear LocalProviderNotInstalled error says how to install it or to use the mock.
"""

import asyncio
import io
from functools import lru_cache
from typing import Any

import httpx

from app.ai.evaluation.bands import word_accuracy
from app.ai.evaluation.signals import clauses, cosine, fluency_from_timings, spoken_words, words
from app.ai.interfaces.types import (
    FluencyResult,
    GrammarIssue,
    GrammarResult,
    LLMResponse,
    PronunciationResult,
    SpeechAudio,
    Transcript,
    WordTiming,
)
from app.core.config import get_settings


class LocalProviderNotInstalled(RuntimeError):
    def __init__(self, capability: str, hint: str = "") -> None:
        super().__init__(
            f"The local '{capability}' provider is not available. {hint or 'Install it with `make models`.'} "
            f"Or set {capability.upper()}_PROVIDER=mock."
        )


@lru_cache
def _whisper() -> Any:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise LocalProviderNotInstalled("stt", "Run `uv sync --group ai` to install faster-whisper.") from exc
    s = get_settings()
    return WhisperModel(s.whisper_model, device=s.whisper_device, compute_type=s.whisper_compute_type)


@lru_cache(maxsize=2)  # one answer is transcribed for the transcript and again for pronunciation
def _transcribe_sync(audio: bytes, language: str) -> Transcript:
    segments, _info = _whisper().transcribe(
        io.BytesIO(audio), language=language, word_timestamps=True, vad_filter=True, beam_size=5
    )
    timings: list[WordTiming] = []
    for seg in segments:
        for w in seg.words or []:
            timings.append(
                WordTiming(word=w.word.strip(), start=max(w.start, 0), end=max(w.end, 0), probability=w.probability)
            )
    text = " ".join(t.word for t in timings)
    return Transcript(
        text=text, words=timings, language=language, english_probability=_english_probability(audio), provider="local"
    )


def _english_probability(audio: bytes) -> float | None:
    """The transcript is forced to English, so speech in another language comes out as odd English words.
    Whisper's language detector (first 30 s) tells the learner that instead of marking nonsense."""
    try:
        from faster_whisper import decode_audio

        _lang, _prob, ranked = _whisper().detect_language(audio=decode_audio(io.BytesIO(audio), sampling_rate=16000))
        return round(float(dict(ranked).get("en", 0.0)), 3)
    except Exception:  # noqa: BLE001 (detection is a hint; marking goes on without it)
        return None


class LocalSpeechToText:
    name = "local"

    async def transcribe(self, audio: bytes, *, language: str = "en") -> Transcript:
        return await asyncio.to_thread(_transcribe_sync, audio, language)


class LocalPronunciationAnalyzer:
    """Per-word clarity from Whisper's word probabilities, aligned to the words that should have been said."""

    name = "local"

    async def analyze(self, audio: bytes, reference_text: str) -> PronunciationResult:
        transcript = await LocalSpeechToText().transcribe(audio)
        heard: dict[str, list[float]] = {}
        for t in transcript.words:
            for w in spoken_words(t.word):
                heard.setdefault(w, []).append(t.probability if t.probability is not None else 0.5)
        scores: dict[str, float] = {}
        for w in spoken_words(reference_text):
            probs = heard.get(w)
            scores[w] = round(probs.pop(0), 3) if probs else 0.3
        if not reference_text.strip() or word_accuracy(reference_text, transcript.text)["reference_words"] == 0:
            scores = {w: round(p[0], 3) for w, p in heard.items() if p}
        weak = sorted(w for w, s in scores.items() if s < 0.6)
        return PronunciationResult(word_scores=scores, likely_mispronounced=weak, provider="local")


class LocalFluencyAnalyzer:
    name = "local"

    async def analyze(self, transcript: Transcript) -> FluencyResult:
        return fluency_from_timings(transcript.words, "local")


class LocalTextToSpeech:
    name = "local"

    async def synthesize(self, text: str, *, voice: str = "default") -> SpeechAudio:
        raise LocalProviderNotInstalled(
            "tts", "Text-to-speech runs offline in scripts/generate_audio.py; the app never calls it live."
        )


class LanguageToolChecker:
    name = "local"

    async def check(self, text: str, *, language: str = "en-US") -> GrammarResult:
        """PTE accepts British and American spelling, so only issues that both variants report are kept."""
        s = get_settings()
        other = "en-GB" if language == "en-US" else "en-US"
        try:
            async with httpx.AsyncClient(timeout=s.ai_timeout_seconds) as client:
                replies = await asyncio.gather(
                    *(
                        client.post(f"{s.languagetool_url}/v2/check", data={"text": text, "language": lang})
                        for lang in (language, other)
                    )
                )
                for reply in replies:
                    reply.raise_for_status()
        except httpx.HTTPError as exc:
            raise LocalProviderNotInstalled(
                "grammar", "Start LanguageTool with `docker compose --profile ai up -d languagetool`."
            ) from exc
        matches, second = (reply.json().get("matches", []) for reply in replies)
        # British -ise spelling is correct too, so the Oxford -ize preference does not count as agreement.
        both = {(m["offset"], m["length"]): m for m in second if not m["rule"]["id"].startswith("OXFORD_SPELLING")}

        def fixes(m: dict[str, Any]) -> list[str]:
            """Suggestions from both variants, so a misspelt "neigbours" offers "neighbours" as well as "neighbors"."""
            mine, theirs = m.get("replacements", [])[:3], both[(m["offset"], m["length"])].get("replacements", [])[:3]
            pairs = zip(mine, theirs, strict=False)
            merged = [str(x["value"]) for pair in pairs for x in pair]
            return list(dict.fromkeys(merged))[:3] or [str(x["value"]) for x in m.get("replacements", [])[:3]]

        issues = [
            GrammarIssue(
                offset=int(m["offset"]),
                length=int(m["length"]),
                message=str(m.get("message", "")),
                replacements=fixes(m),
                rule_id=str(m.get("rule", {}).get("id", "")),
                category=str(m.get("rule", {}).get("category", {}).get("id", "")),
            )
            for m in matches
            if (m["offset"], m["length"]) in both
        ]
        return GrammarResult(issues=issues, provider="local")


@lru_cache
def _sentence_model() -> Any:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise LocalProviderNotInstalled(
            "embedder", "Run `uv sync --group ai` to install sentence-transformers."
        ) from exc
    return SentenceTransformer(get_settings().embedding_model)


class LocalEmbedder:
    name = "local"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        def run() -> list[list[float]]:
            vectors = _sentence_model().encode(texts, normalize_embeddings=True)
            return [[float(x) for x in v] for v in vectors]

        return await asyncio.to_thread(run)


@lru_cache
def _entailment_model() -> Any:
    try:
        from sentence_transformers import CrossEncoder
    except ImportError as exc:
        raise LocalProviderNotInstalled(
            "embedder", "Run `uv sync --group ai` to install sentence-transformers."
        ) from exc
    return CrossEncoder(get_settings().entailment_model, max_length=512, model_kwargs={"dtype": "float32"})


class LocalKeyPointMatcher:
    """Does the response state each point? A text-entailment model, or a very close clause (calibration: DECISIONS)."""

    name = "local"
    TEMPLATE = "The writer or speaker covers this point: {}."
    CLAUSE_MATCH = 0.55  # unrelated answers stay below this about 99% of the time

    async def scores(self, points: list[str], response: str) -> list[float]:
        if not points or not response.strip():
            return [0.0 for _ in points]

        def entail() -> list[float]:
            model = _entailment_model()
            labels = {str(v).lower(): int(k) for k, v in model.model.config.id2label.items()}
            # The whole answer and each paragraph: a point made in one paragraph of an essay still counts.
            paragraphs = [p.strip() for p in response.split("\n") if len(words(p)) >= 8]
            views = list(dict.fromkeys([response, *paragraphs]))
            pairs = [(v, self.TEMPLATE.format(p)) for p in points for v in views]
            probs = [float(x[labels["entailment"]]) for x in model.predict(pairs, apply_softmax=True)]
            n = len(views)
            return [max(probs[i * n : (i + 1) * n]) for i in range(len(points))]

        parts = clauses(response)
        entailed, vectors = await asyncio.gather(asyncio.to_thread(entail), LocalEmbedder().embed([*points, *parts]))
        kp, rs = vectors[: len(points)], vectors[len(points) :]
        close = [max(cosine(k, r) for r in rs) for k in kp]
        return [
            round(min(1.0, max(e, c if c >= self.CLAUSE_MATCH else 0.0)), 4)
            for e, c in zip(entailed, close, strict=True)
        ]


class OllamaLLM:
    name = "local"

    @property
    def model(self) -> str:
        return get_settings().llm_model

    async def complete(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 400,
        schema: dict[str, Any] | None = None,
        think: bool = False,
    ) -> LLMResponse:
        s = get_settings()
        body: dict[str, Any] = {
            "model": s.llm_model,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "think": think,
            # Reasoning tokens count towards the limit, so leave room for them.
            "options": {
                "num_predict": max_tokens + (2000 if think else 0),
                "num_ctx": 8192,
                "temperature": 0.0 if schema else 0.3,
            },
        }
        if schema:
            body["format"] = schema
        try:
            async with httpx.AsyncClient(timeout=s.ai_timeout_seconds) as client:
                r = await client.post(f"{s.ollama_url}/api/generate", json=body)
                r.raise_for_status()
        except httpx.HTTPError as exc:
            raise LocalProviderNotInstalled(
                "llm", f"Start Ollama (`docker compose --profile ai up -d ollama`) and pull {s.llm_model}."
            ) from exc
        text = str(r.json().get("response", "")).strip()
        if think and not text:  # it ran out of room while reasoning: answer directly instead
            return await self.complete(prompt, system=system, max_tokens=max_tokens, schema=schema)
        return LLMResponse(text=text, provider="local", model=s.llm_model)
