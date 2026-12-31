"""Pure-Python 8-bit chiptune sound effects (100% original, muted by default)."""

from __future__ import annotations

import io
import math
import struct
import wave
from typing import Dict

try:
    import winsound
except Exception:  # pragma: no cover
    winsound = None


def _synth_square_wav(notes: list[tuple[float, float]], volume: float = 0.14, sample_rate: int = 22050) -> bytes:
    """Generate a tiny mono 16-bit PCM WAV buffer from (frequency_hz, duration_sec) pairs."""
    frames = bytearray()
    amp = int(32767 * max(0.01, min(0.5, volume)))
    for freq, dur in notes:
        n_samples = max(1, int(sample_rate * dur))
        for i in range(n_samples):
            t = i / sample_rate
            env = 1.0 - (i / n_samples) * 0.65
            val = amp * env if math.sin(2.0 * math.pi * freq * t) >= 0 else -amp * env
            frames.extend(struct.pack("<h", int(val)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return buf.getvalue()


class ChiptuneSfx:
    """Lightweight async sound player — silent by default until user enables Sound in Tray."""

    def __init__(self, enabled: bool = False) -> None:
        self.enabled = bool(enabled)
        self._clips: Dict[str, bytes] = {
            "jump": _synth_square_wav([(392.0, 0.045), (587.3, 0.06)]),
            "bounce": _synth_square_wav([(330.0, 0.035), (523.3, 0.04), (784.0, 0.07)]),
            "coin": _synth_square_wav([(987.8, 0.045), (1318.5, 0.085)]),
            "stomp": _synth_square_wav([(261.6, 0.04), (392.0, 0.055)]),
            "box": _synth_square_wav([(523.3, 0.04), (659.3, 0.04), (784.0, 0.06)]),
            "clear": _synth_square_wav([(523.3, 0.05), (659.3, 0.05), (784.0, 0.05), (1046.5, 0.11)]),
            "hurt": _synth_square_wav([(220.0, 0.06), (164.8, 0.09)]),
        }

    def play(self, name: str) -> None:
        if not self.enabled or winsound is None:
            return
        clip = self._clips.get(name)
        if not clip:
            return
        try:
            winsound.PlaySound(clip, winsound.SND_MEMORY | winsound.SND_ASYNC)
        except Exception:
            pass
