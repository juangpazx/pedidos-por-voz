"""Speech to text, locally, with faster-whisper. No audio leaves the server.

WhatsApp voice notes arrive as OGG/Opus; faster-whisper decodes them through PyAV.
The catalog names go in as initial_prompt so Whisper spells brands right.
"""
import io
import os

from extract import CATALOG

_model = None
HINT = "Pedido de bar: " + ", ".join(p["name"] for p in CATALOG["products"]) + "."


def transcribe(audio: bytes) -> str:
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
    segments, _ = _model.transcribe(io.BytesIO(audio), language="es", initial_prompt=HINT, vad_filter=True)
    return " ".join(s.text.strip() for s in segments)
