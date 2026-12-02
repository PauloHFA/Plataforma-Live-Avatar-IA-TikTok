"""Cliente TTS desacoplado com cache, timeout (<=4s) e contingência."""

from __future__ import annotations

import asyncio
import html
import io
import logging
import wave
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import httpx

from services.models import Emotion, VisemeFrame
from services.orchestrator.voice.cache import AudioCache
from services.orchestrator.voice.visemes import (
    generate_visemes_from_text,
    synthesize_sine_wav,
)

logger = logging.getLogger(__name__)


@dataclass
class TTSResult:
    audio_path: Path
    visemes: list[VisemeFrame]
    cache_hit: bool
    used_fallback: bool
    latency_ms: float
    char_count: int


class TTSClient(ABC):
    @abstractmethod
    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        emotion: Emotion,
        timeout_seconds: float,
    ) -> tuple[bytes, list[VisemeFrame]]:
        """Retorna (bytes WAV, timeline de visemes)."""


class MockSineTTSClient(TTSClient):
    """Sintetizador local leve para testes e simulação."""

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        emotion: Emotion,
        timeout_seconds: float,
    ) -> tuple[bytes, list[VisemeFrame]]:
        del voice, emotion, timeout_seconds
        wav_bytes, duration = synthesize_sine_wav(text)
        visemes = generate_visemes_from_text(text, duration)
        return wav_bytes, visemes


class AzureSpeechTTSClient(TTSClient):
    """Cliente REST Azure Speech (pt-BR neural + SSML)."""

    def __init__(self, *, api_key: str, region: str) -> None:
        self.api_key = api_key
        self.region = region
        self._client = httpx.AsyncClient()

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        emotion: Emotion,
        timeout_seconds: float,
    ) -> tuple[bytes, list[VisemeFrame]]:
        if not self.api_key:
            raise RuntimeError("TTS_API_KEY não configurada para Azure Speech")

        safe_text = html.escape(text)
        pitch = "+6%" if emotion in (Emotion.ALEGRE, Emotion.SURPRESA) else "+0%"
        ssml = (
            f"<speak version='1.0' xml:lang='pt-BR'>"
            f"<voice name='{voice}'><prosody pitch='{pitch}'>{safe_text}</prosody></voice>"
            f"</speak>"
        )
        url = f"https://{self.region}.tts.speech.microsoft.com/cognitiveservices/v1"
        resp = await self._client.post(
            url,
            headers={
                "Ocp-Apim-Subscription-Key": self.api_key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "riff-16khz-16bit-mono-pcm",
            },
            content=ssml.encode("utf-8"),
            timeout=timeout_seconds,
        )
        resp.raise_for_status()
        wav_bytes = resp.content
        duration = max(0.5, len(wav_bytes) / (16000 * 2))
        visemes = generate_visemes_from_text(text, duration)
        return wav_bytes, visemes

    async def close(self) -> None:
        await self._client.aclose()


def _wav_duration_seconds(wav_bytes: bytes, fallback_bps: int = 32000) -> float:
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0 and frames > 0:
                return max(0.3, frames / float(rate))
    except Exception:
        pass
    return max(0.5, len(wav_bytes) / float(fallback_bps))


class OpenAITTSClient(TTSClient):
    """Cliente REST OpenAI TTS (ou endpoint compatível) retornando WAV nativo."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini-tts",
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._client = httpx.AsyncClient()

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        emotion: Emotion,
        timeout_seconds: float,
    ) -> tuple[bytes, list[VisemeFrame]]:
        del emotion
        if not self.api_key:
            raise RuntimeError("TTS_API_KEY / LLM_API_KEY não configurada para OpenAI TTS")

        selected_voice = voice if "Neural" not in voice else "coral"
        resp = await self._client.post(
            f"{self.base_url}/audio/speech",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "voice": selected_voice,
                "input": text,
                "response_format": "wav",
            },
            timeout=timeout_seconds,
        )
        resp.raise_for_status()
        audio_bytes = resp.content
        duration = _wav_duration_seconds(audio_bytes, fallback_bps=48000)
        visemes = generate_visemes_from_text(text, duration)
        return audio_bytes, visemes

    async def close(self) -> None:
        await self._client.aclose()


class EdgeTTSClient(TTSClient):
    """Cliente gratuito Microsoft Edge Neural TTS (pt-BR) retornando MP3 para Godot 4.x."""

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        emotion: Emotion,
        timeout_seconds: float,
    ) -> tuple[bytes, list[VisemeFrame]]:
        try:
            import edge_tts
        except ImportError as exc:
            raise RuntimeError(
                "edge-tts não instalado. Execute `pip install '.[tts]'` ou use TTS_PROVIDER=mock."
            ) from exc

        pitch = "+4Hz" if emotion in (Emotion.ALEGRE, Emotion.SURPRESA) else "+0Hz"
        selected_voice = voice if "Neural" in voice else "pt-BR-FranciscaNeural"
        comm = edge_tts.Communicate(
            text=text,
            voice=selected_voice,
            pitch=pitch,
            boundary="WordBoundary",
            connect_timeout=max(2, int(timeout_seconds)),
            receive_timeout=max(4, int(timeout_seconds * 2)),
        )
        audio_chunks = bytearray()
        end_ticks = 0
        async for chunk in comm.stream():
            kind = chunk.get("type")
            if kind == "audio":
                data = chunk.get("data")
                if isinstance(data, (bytes, bytearray)):
                    audio_chunks.extend(data)
            elif kind == "WordBoundary":
                offset = int(chunk.get("offset", 0) or 0)
                dur = int(chunk.get("duration", 0) or 0)
                end_ticks = max(end_ticks, offset + dur)

        if not audio_chunks:
            raise RuntimeError("EdgeTTS retornou áudio vazio")

        audio_bytes = bytes(audio_chunks)
        # WordBoundary ticks estão em unidades de 100 ns; fallback ~48 kbps (6000 B/s)
        duration = (
            max(0.4, end_ticks / 10_000_000.0)
            if end_ticks > 0
            else max(0.5, len(audio_bytes) / 6000.0)
        )
        visemes = generate_visemes_from_text(text, duration)
        return audio_bytes, visemes


class VoiceService:
    """Orquestra síntese de voz com cache e arquivo de contingência (RF-16, CA-13)."""

    def __init__(
        self,
        *,
        client: TTSClient,
        cache: AudioCache,
        voice: str = "pt-BR-FranciscaNeural",
        timeout_seconds: float = 4.0,
    ) -> None:
        self.client = client
        self.cache = cache
        self.voice = voice
        self.timeout_seconds = timeout_seconds
        self._fallback_text = "Opa, deu uma interferência aqui na nave!"

    @property
    def _cache_voice(self) -> str:
        return f"{type(self.client).__name__}:{self.voice}"

    def _ensure_fallback_audio(self) -> tuple[Path, list[VisemeFrame]]:
        cached = self.cache.get("fallback", self._fallback_text)
        if cached is not None:
            return cached
        wav_bytes, dur = synthesize_sine_wav(self._fallback_text)
        visemes = generate_visemes_from_text(self._fallback_text, dur)
        path = self.cache.put("fallback", self._fallback_text, wav_bytes, visemes)
        return path, visemes

    async def prewarm_phrases(
        self, phrases: list[str], *, emotion: Emotion = Emotion.ALEGRE
    ) -> int:
        """Pré-aquece saudações e falas de contingência no startup."""
        self._ensure_fallback_audio()
        warmed = 0
        for phrase in phrases:
            cleaned = phrase.strip()
            if not cleaned:
                continue
            if self.cache.get(self._cache_voice, cleaned) is None:
                await self.synthesize_speech(cleaned, emotion=emotion)
                warmed += 1
        return warmed

    async def synthesize_speech(self, text: str, emotion: Emotion = Emotion.NEUTRA) -> TTSResult:
        loop = asyncio.get_running_loop()
        started = loop.time()

        cache_voice = self._cache_voice
        cached = self.cache.get(cache_voice, text)
        if cached is not None:
            path, visemes = cached
            return TTSResult(
                audio_path=path,
                visemes=visemes,
                cache_hit=True,
                used_fallback=False,
                latency_ms=(loop.time() - started) * 1000.0,
                char_count=0,
            )

        try:
            wav_bytes, visemes = await asyncio.wait_for(
                self.client.synthesize(
                    text=text,
                    voice=self.voice,
                    emotion=emotion,
                    timeout_seconds=self.timeout_seconds,
                ),
                timeout=self.timeout_seconds,
            )
            path = self.cache.put(cache_voice, text, wav_bytes, visemes)
            return TTSResult(
                audio_path=path,
                visemes=visemes,
                cache_hit=False,
                used_fallback=False,
                latency_ms=(loop.time() - started) * 1000.0,
                char_count=len(text),
            )
        except Exception as exc:
            logger.warning("TTS falhou/expirou (%s); usando áudio de contingência", exc)
            path, visemes = self._ensure_fallback_audio()
            return TTSResult(
                audio_path=path,
                visemes=visemes,
                cache_hit=True,
                used_fallback=True,
                latency_ms=(loop.time() - started) * 1000.0,
                char_count=0,
            )
