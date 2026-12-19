"""Optional free Edge TTS commentary audio generator with LRU temp-file cache."""

from __future__ import annotations

import hashlib
import logging
import re
import tempfile
from collections import OrderedDict
from pathlib import Path

from app.models import PersonaId

logger = logging.getLogger(__name__)

MAX_CACHED_CLIPS = 64
AUDIO_ID_PATTERN = re.compile(r"^[a-f0-9]{16}$")

PERSONA_VOICES: dict[PersonaId, tuple[str, str]] = {
    PersonaId.GASLIGHT_COACH: ("en-GB-RyanNeural", "+4%"),
    PersonaId.DISAPPOINTED_DAD: ("en-US-GuyNeural", "-6%"),
    PersonaId.ESPORTS_CASTER: ("en-US-DavisNeural", "+10%"),
}


class VoiceService:
    """Lightweight async edge-tts wrapper that never stalls or crashes gameplay."""

    def __init__(
        self,
        *,
        cache_dir: Path | None = None,
        max_clips: int = MAX_CACHED_CLIPS,
    ) -> None:
        self._cache_dir = (
            cache_dir
            if cache_dir is not None
            else Path(tempfile.gettempdir()) / "gilded_gambit_voice"
        )
        self._max_clips = max_clips
        self._cache: OrderedDict[str, Path] = OrderedDict()
        self._warned_missing_lib = False

    def _compute_audio_id(self, persona: PersonaId, text: str) -> str:
        digest = hashlib.sha256(f"{persona.value}:{text.strip()}".encode()).hexdigest()
        return digest[:16]

    def get_audio_path(self, audio_id: str) -> Path | None:
        """Return cached MP3 path if present and safe, otherwise None."""
        if not AUDIO_ID_PATTERN.match(audio_id):
            return None
        path = self._cache.get(audio_id)
        if path is not None and path.is_file():
            self._cache.move_to_end(audio_id)
            return path
        candidate = self._cache_dir / f"{audio_id}.mp3"
        if candidate.is_file():
            self._cache[audio_id] = candidate
            self._cache.move_to_end(audio_id)
            return candidate
        return None

    async def synthesize(self, text: str, persona: PersonaId) -> str | None:
        """Generate (or reuse cached) MP3 commentary audio and return its audio_id."""
        cleaned = text.strip()
        if not cleaned:
            return None

        audio_id = self._compute_audio_id(persona, cleaned)
        existing = self.get_audio_path(audio_id)
        if existing is not None:
            return audio_id

        try:
            import edge_tts  # type: ignore[import-not-found]
        except ImportError:
            if not self._warned_missing_lib:
                self._warned_missing_lib = True
                logger.warning("edge-tts not installed; commentary voice disabled.")
            return None

        voice_name, rate = PERSONA_VOICES.get(
            persona, PERSONA_VOICES[PersonaId.ESPORTS_CASTER]
        )
        target_path = self._cache_dir / f"{audio_id}.mp3"

        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            communicator = edge_tts.Communicate(
                text=cleaned, voice=voice_name, rate=rate
            )
            await communicator.save(str(target_path))
            if not target_path.is_file() or target_path.stat().st_size == 0:
                return None

            self._cache[audio_id] = target_path
            self._cache.move_to_end(audio_id)
            while len(self._cache) > self._max_clips:
                _, evicted = self._cache.popitem(last=False)
                evicted.unlink(missing_ok=True)
            return audio_id
        except Exception as exc:  # noqa: BLE001
            logger.warning("edge-tts synthesis failed (%s); skipping voice.", exc)
            target_path.unlink(missing_ok=True)
            return None
