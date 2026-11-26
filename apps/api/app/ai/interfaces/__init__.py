"""AI capability interfaces. Each has a local (default) and a mock implementation."""

from typing import Any, Protocol, runtime_checkable

from app.ai.interfaces.types import (
    FluencyResult,
    GrammarResult,
    LLMResponse,
    PronunciationResult,
    SpeechAudio,
    Transcript,
)


@runtime_checkable
class SpeechToText(Protocol):
    name: str

    async def transcribe(self, audio: bytes, *, language: str = "en") -> Transcript: ...


@runtime_checkable
class PronunciationAnalyzer(Protocol):
    name: str

    async def analyze(self, audio: bytes, reference_text: str) -> PronunciationResult: ...


@runtime_checkable
class FluencyAnalyzer(Protocol):
    name: str

    async def analyze(self, transcript: Transcript) -> FluencyResult: ...


@runtime_checkable
class TextToSpeech(Protocol):
    name: str

    async def synthesize(self, text: str, *, voice: str = "default") -> SpeechAudio: ...


@runtime_checkable
class GrammarChecker(Protocol):
    name: str

    async def check(self, text: str, *, language: str = "en-US") -> GrammarResult: ...


@runtime_checkable
class Embedder(Protocol):
    name: str

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


@runtime_checkable
class KeyPointMatcher(Protocol):
    """How well a response covers each expected point: 0..1 per point, 0.5 or more means covered."""

    name: str

    async def scores(self, points: list[str], response: str) -> list[float]: ...


@runtime_checkable
class LLM(Protocol):
    name: str

    async def complete(
        self,
        prompt: str,
        *,
        system: str = "",
        max_tokens: int = 400,
        schema: dict[str, Any] | None = None,
        think: bool = False,
    ) -> LLMResponse: ...


__all__ = [
    "LLM",
    "Embedder",
    "FluencyAnalyzer",
    "GrammarChecker",
    "KeyPointMatcher",
    "PronunciationAnalyzer",
    "SpeechToText",
    "TextToSpeech",
]
