
import asyncio
import logging
import os
import tempfile
import threading
from typing import Optional

from fastapi.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)

_whisper_model = None
_model_lock = threading.Lock()
_transcription_slots: Optional[asyncio.Semaphore] = None


def _slots() -> asyncio.Semaphore:
    # Created lazily so it binds to the running event loop.
    global _transcription_slots
    if _transcription_slots is None:
        from app.config.settings import settings

        _transcription_slots = asyncio.Semaphore(
            max(1, settings.CASE_TRANSCRIPTION_CONCURRENCY)
        )
    return _transcription_slots


def _get_model():
    global _whisper_model
    if _whisper_model is not None:
        return _whisper_model
    # Serialise first load: concurrent requests must not each load the model.
    with _model_lock:
        if _whisper_model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError:
                raise RuntimeError(
                    "faster-whisper is not installed. "
                    "Run: pip install faster-whisper"
                )
            model_size = os.getenv("WHISPER_MODEL_SIZE", "small")
            device     = os.getenv("WHISPER_DEVICE", "cpu")
            compute    = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
            # CTranslate2 defaults to few CPU threads; use most of the cores
            # (leave headroom for the API server) unless overridden.
            threads = int(os.getenv("WHISPER_CPU_THREADS", "0")) or max(
                1, min(8, (os.cpu_count() or 4) - 2)
            )
            logger.info(
                f"Loading faster-whisper model: {model_size} on {device} "
                f"({compute}, cpu_threads={threads})"
            )
            _whisper_model = WhisperModel(
                model_size, device=device, compute_type=compute, cpu_threads=threads
            )
            logger.info("faster-whisper model loaded successfully")
    return _whisper_model


async def preload_model() -> None:
    """Load the model at startup so the first consultation avoids the cold start."""
    if os.getenv("WHISPER_PRELOAD", "1") != "1":
        return
    try:
        await run_in_threadpool(_get_model)
    except Exception:
        logger.exception("Whisper preload failed; it will be retried on first use")


def _transcribe_sync(
    audio_bytes: bytes,
    language: Optional[str] = None,
    initial_prompt: Optional[str] = None,
) -> tuple[str, list]:
    model = _get_model()

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        effective_lang = language or os.getenv("WHISPER_LANGUAGE", "en")

        # Defaults preserve the previous behaviour; tune via env once measured
        # on real audio (WHISPER_BEAM_SIZE, WHISPER_TEMPERATURE_FALLBACK=1,
        # WHISPER_HOTWORDS="ATHEROLYZIN, MIGRANONE, ...").
        beam_size = int(os.getenv("WHISPER_BEAM_SIZE", "2"))
        temperature = (
            [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
            if os.getenv("WHISPER_TEMPERATURE_FALLBACK", "0") == "1"
            else 0.0
        )
        transcribe_kwargs = dict(
            language=effective_lang,
            beam_size=beam_size,
            temperature=temperature,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 1000, "speech_pad_ms": 300},
            condition_on_previous_text=False,
        )
        if initial_prompt:
            transcribe_kwargs["initial_prompt"] = initial_prompt
        hotwords = os.getenv("WHISPER_HOTWORDS", "").strip()
        if hotwords:
            transcribe_kwargs["hotwords"] = hotwords

        # Word-level confidence lets the review screen mark words Whisper was
        # unsure about. It costs some decoding time, so it is opt-in.
        want_words = os.getenv("WHISPER_WORD_CONFIDENCE", "0") == "1"
        if want_words:
            transcribe_kwargs["word_timestamps"] = True
        low_threshold = float(os.getenv("WHISPER_LOW_CONFIDENCE", "0.5"))

        segments, info = model.transcribe(tmp_path, **transcribe_kwargs)

        pieces: list[str] = []
        low_confidence: list[dict] = []
        for seg in segments:
            pieces.append(seg.text.strip())
            for word in (getattr(seg, "words", None) or []):
                probability = getattr(word, "probability", None)
                if probability is not None and probability < low_threshold:
                    low_confidence.append({
                        "word": str(word.word).strip(),
                        "start": round(float(word.start), 2),
                        "probability": round(float(probability), 2),
                    })
        transcript = " ".join(pieces)
        logger.info(
            f"Transcribed {info.duration:.1f}s | "
            f"lang={info.language} (prob={info.language_probability:.2f}) | "
            f"prompt={'yes' if initial_prompt else 'no'} | "
            f"low_conf_words={len(low_confidence)}"
        )
        return transcript.strip(), low_confidence[:200]

    finally:
        os.unlink(tmp_path)


# 16 kHz mono 16-bit WAV is 32 KB/s; below ~0.3 s there is no usable speech.
_MIN_SPEECH_WAV_BYTES = 44 + 9_600


async def transcribe_audio_detailed(
    audio_bytes: bytes,
    language: Optional[str] = None,
    initial_prompt: Optional[str] = None,
    short: bool = False,
    allow_empty: bool = False,
) -> tuple[str, list]:
    """Transcribe; returns (text, low_confidence_words).

    ``allow_empty`` is for one piece of a multi-part recording: a segment
    that holds only silence (a pause, a section switch) returns ``("", [])``
    instead of raising, so it cannot sink the other segments.

    ``short`` (used for brief spoken answers) skips the concurrency gate so a
    quick reply is never queued behind a long consultation transcription.
    """
    if not audio_bytes:
        raise ValueError("Empty audio bytes received")

    if allow_empty and len(audio_bytes) < _MIN_SPEECH_WAV_BYTES:
        # Header plus a fraction of a second of audio: nothing to transcribe.
        return "", []

    if short:
        transcript, low_confidence = await run_in_threadpool(
            _transcribe_sync, audio_bytes, language, initial_prompt
        )
    else:
        async with _slots():
            transcript, low_confidence = await run_in_threadpool(
                _transcribe_sync, audio_bytes, language, initial_prompt
            )

    if not transcript:
        if allow_empty:
            return "", []
        raise ValueError("Transcription returned empty result")

    return transcript, low_confidence


async def transcribe_audio(
    audio_bytes: bytes,
    language: Optional[str] = None,
    initial_prompt: Optional[str] = None,
    short: bool = False,
) -> str:
    transcript, _ = await transcribe_audio_detailed(
        audio_bytes, language, initial_prompt, short
    )
    return transcript
