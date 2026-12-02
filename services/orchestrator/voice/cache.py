"""Cache local determinístico de áudio e visemes para saudações e falas frequentes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from services.models import VisemeFrame


class AudioCache:
    """Armazena WAV + JSON de visemes por hash SHA-256 de (voz, texto)."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _key(voice: str, text: str) -> str:
        digest = hashlib.sha256(f"{voice}::{text.strip()}".encode()).hexdigest()
        return digest[:24]

    def get(self, voice: str, text: str) -> tuple[Path, list[VisemeFrame]] | None:
        key = self._key(voice, text)
        meta_path = self.cache_dir / f"{key}.visemes.json"
        if not meta_path.exists():
            return None
        audio_path: Path | None = None
        for ext in ("wav", "mp3"):
            candidate = self.cache_dir / f"{key}.{ext}"
            if candidate.exists():
                audio_path = candidate
                break
        if audio_path is None:
            return None
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        frames = [VisemeFrame.model_validate(item) for item in raw]
        return audio_path.resolve(), frames

    def put(
        self,
        voice: str,
        text: str,
        audio_bytes: bytes,
        visemes: list[VisemeFrame],
    ) -> Path:
        key = self._key(voice, text)
        ext = "wav" if audio_bytes[:4] == b"RIFF" else "mp3"
        other_ext = "mp3" if ext == "wav" else "wav"
        stale_path = self.cache_dir / f"{key}.{other_ext}"
        if stale_path.exists():
            stale_path.unlink()
        audio_path = self.cache_dir / f"{key}.{ext}"
        meta_path = self.cache_dir / f"{key}.visemes.json"
        audio_path.write_bytes(audio_bytes)
        meta_path.write_text(
            json.dumps([v.model_dump() for v in visemes], ensure_ascii=False),
            encoding="utf-8",
        )
        return audio_path.resolve()
